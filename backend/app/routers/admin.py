import hashlib
import os
import shutil
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from PIL import Image
from io import BytesIO
from ..config import (
    ADMIN_USER, ADMIN_PASSWORD, PHOTOS_DIR, THUMBNAILS_DIR, TEMP_DIR, BACKUPS_DIR,
    ALLOWED_MIME, MAX_UPLOAD_BYTES, OFFLINE_TIMEOUT_SECONDS,
)
from ..database import get_db
from ..models import Device, Photo, Album, AlbumPhoto, Command
from ..schemas import (
    AdminLoginIn, AdminLoginOut, CreateCommandIn, AlbumIn, AlbumAddPhotoIn,
)
from ..security import create_admin_token, verify_admin_token

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(verify_admin_token)])
public_router = APIRouter(prefix="/api/admin", tags=["admin"])

def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

@public_router.post("/auth/login", response_model=AdminLoginOut)
def login(payload: AdminLoginIn):
    if payload.username != ADMIN_USER or payload.password != ADMIN_PASSWORD:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    return AdminLoginOut(access_token=create_admin_token())

@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    cutoff = _now() - timedelta(seconds=OFFLINE_TIMEOUT_SECONDS)
    devices = db.query(Device).all()
    for d in devices:
        d.online = bool(d.last_heartbeat and d.last_heartbeat >= cutoff)
    db.commit()
    return {
        "total_photos": db.query(Photo).count(),
        "total_albums": db.query(Album).count(),
        "total_devices": len(devices),
        "online_devices": sum(1 for d in devices if d.online),
        "pending_commands": db.query(Command).filter(Command.status == "pending").count(),
        "storage_bytes": sum(p.file_size for p in db.query(Photo).all()),
    }

@router.get("/devices")
def list_devices(db: Session = Depends(get_db)):
    cutoff = _now() - timedelta(seconds=OFFLINE_TIMEOUT_SECONDS)
    out = []
    for d in db.query(Device).all():
        online = bool(d.last_heartbeat and d.last_heartbeat >= cutoff)
        if d.online != online:
            d.online = online
            db.commit()
        out.append({
            "device_id": d.device_id, "device_name": d.device_name,
            "chip_model": d.chip_model, "firmware_version": d.firmware_version,
            "mac_address": d.mac_address, "online": d.online,
            "last_heartbeat": d.last_heartbeat, "current_photo_id": d.current_photo_id,
            "playback_status": d.playback_status, "wifi_rssi": d.wifi_rssi,
            "free_heap": d.free_heap, "uptime": d.uptime,
            "registered_at": d.registered_at,
        })
    return out

@router.get("/devices/{device_id}")
def device_detail(device_id: str, db: Session = Depends(get_db)):
    d = db.query(Device).filter(Device.device_id == device_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="设备不存在")
    cmds = db.query(Command).filter(Command.device_id == device_id).order_by(
        Command.created_at.desc()).limit(20).all()
    return {
        "device": {
            "device_id": d.device_id, "device_name": d.device_name,
            "online": d.online, "last_heartbeat": d.last_heartbeat,
            "current_photo_id": d.current_photo_id, "playback_status": d.playback_status,
            "wifi_rssi": d.wifi_rssi, "free_heap": d.free_heap, "uptime": d.uptime,
            "chip_model": d.chip_model, "firmware_version": d.firmware_version,
            "mac_address": d.mac_address,
        },
        "commands": [{
            "command_id": c.command_id, "command_type": c.command_type,
            "status": c.status, "created_at": c.created_at,
            "completed_at": c.completed_at, "error_message": c.error_message,
        } for c in cmds],
    }

@router.post("/commands")
def create_command(payload: CreateCommandIn, db: Session = Depends(get_db)):
    d = db.query(Device).filter(Device.device_id == payload.device_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="设备不存在")
    if payload.command_type == "SET_PHOTO":
        if not payload.photo_id or not db.query(Photo).filter(Photo.photo_id == payload.photo_id).first():
            raise HTTPException(status_code=400, detail="照片不存在")
    cmd = Command(
        device_id=payload.device_id,
        command_type=payload.command_type,
        photo_id=payload.photo_id,
        status="pending",
    )
    db.add(cmd)
    db.commit()
    return {"command_id": cmd.command_id, "status": "pending"}

@router.get("/photos")
def list_photos(db: Session = Depends(get_db)):
    return [{
        "photo_id": p.photo_id, "filename": p.filename, "file_size": p.file_size,
        "mime_type": p.mime_type, "width": p.width, "height": p.height,
        "sha256": p.sha256, "created_at": p.created_at,
        "thumbnail_url": f"/api/admin/photos/{p.photo_id}/thumbnail",
    } for p in db.query(Photo).order_by(Photo.created_at.desc()).all()]

@router.post("/photos/upload")
async def upload_photo(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if file.content_type not in ALLOWED_MIME:
        raise HTTPException(status_code=400, detail="不支持的文件类型")
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="文件超过 20MB")
    if not data:
        raise HTTPException(status_code=400, detail="空文件")
    digest = hashlib.sha256(data).hexdigest()
    ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}[file.content_type]
    filename = digest + ext
    target = PHOTOS_DIR / filename
    if not target.exists():
        temp = TEMP_DIR / (uuid.uuid4().hex + ext)
        temp.write_bytes(data)
        os.replace(temp, target)
    w = h = None
    try:
        with Image.open(BytesIO(data)) as im:
            w, h = im.size
            thumb = im.copy()
            thumb.thumbnail((320, 320))
            thumb.convert("RGB").save(THUMBNAILS_DIR / (digest + ".jpg"), "JPEG", quality=80)
    except Exception:
        pass
    photo = db.query(Photo).filter(Photo.photo_id == digest).first()
    if not photo:
        photo = Photo(
            photo_id=digest, filename=filename, file_size=len(data),
            mime_type=file.content_type, sha256=digest, width=w, height=h,
        )
        db.add(photo)
        db.commit()
    return {"photo_id": digest, "file_size": len(data), "duplicate": False}

@router.get("/photos/{photo_id}/thumbnail")
def photo_thumbnail(photo_id: str, db: Session = Depends(get_db)):
    photo = db.query(Photo).filter(Photo.photo_id == photo_id).first()
    if not photo:
        raise HTTPException(status_code=404, detail="照片不存在")
    path = THUMBNAILS_DIR / (photo.photo_id + ".jpg")
    if path.is_file():
        return FileResponse(path, media_type="image/jpeg")
    return FileResponse(PHOTOS_DIR / photo.filename, media_type=photo.mime_type)

@router.get("/photos/{photo_id}/original")
def photo_original(photo_id: str, db: Session = Depends(get_db)):
    photo = db.query(Photo).filter(Photo.photo_id == photo_id).first()
    if not photo:
        raise HTTPException(status_code=404, detail="照片不存在")
    return FileResponse(PHOTOS_DIR / photo.filename, media_type=photo.mime_type)

@router.delete("/photos/{photo_id}")
def delete_photo(photo_id: str, db: Session = Depends(get_db)):
    photo = db.query(Photo).filter(Photo.photo_id == photo_id).first()
    if not photo:
        raise HTTPException(status_code=404, detail="照片不存在")
    db.query(AlbumPhoto).filter(AlbumPhoto.photo_id == photo_id).delete()
    db.delete(photo)
    db.commit()
    for path in (PHOTOS_DIR / photo.filename, THUMBNAILS_DIR / (photo_id + ".jpg")):
        try:
            path.unlink(missing_ok=True)
        except Exception:
            pass
    return {"ok": True}

@router.get("/albums")
def list_albums(db: Session = Depends(get_db)):
    return [{
        "album_id": a.album_id, "name": a.name, "description": a.description,
        "photo_count": db.query(AlbumPhoto).filter(AlbumPhoto.album_id == a.album_id).count(),
        "created_at": a.created_at,
    } for a in db.query(Album).order_by(Album.created_at.desc()).all()]

@router.post("/albums")
def create_album(payload: AlbumIn, db: Session = Depends(get_db)):
    a = Album(name=payload.name, description=payload.description)
    db.add(a)
    db.commit()
    return {"album_id": a.album_id}

@router.put("/albums/{album_id}")
def update_album(album_id: str, payload: AlbumIn, db: Session = Depends(get_db)):
    a = db.query(Album).filter(Album.album_id == album_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="相册不存在")
    a.name = payload.name
    a.description = payload.description
    db.commit()
    return {"ok": True}

@router.delete("/albums/{album_id}")
def delete_album(album_id: str, db: Session = Depends(get_db)):
    a = db.query(Album).filter(Album.album_id == album_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="相册不存在")
    db.query(AlbumPhoto).filter(AlbumPhoto.album_id == album_id).delete()
    db.delete(a)
    db.commit()
    return {"ok": True}

@router.get("/albums/{album_id}/photos")
def album_photos(album_id: str, db: Session = Depends(get_db)):
    rows = db.query(AlbumPhoto).filter(AlbumPhoto.album_id == album_id).order_by(
        AlbumPhoto.display_order).all()
    out = []
    for r in rows:
        p = db.query(Photo).filter(Photo.photo_id == r.photo_id).first()
        if p:
            out.append({"photo_id": p.photo_id, "filename": p.filename,
                        "thumbnail_url": f"/api/admin/photos/{p.photo_id}/thumbnail"})
    return out

@router.post("/albums/{album_id}/photos")
def add_photo_to_album(album_id: str, payload: AlbumAddPhotoIn, db: Session = Depends(get_db)):
    if not db.query(Album).filter(Album.album_id == album_id).first():
        raise HTTPException(status_code=404, detail="相册不存在")
    if not db.query(Photo).filter(Photo.photo_id == payload.photo_id).first():
        raise HTTPException(status_code=404, detail="照片不存在")
    exists = db.query(AlbumPhoto).filter(AlbumPhoto.album_id == album_id,
                                        AlbumPhoto.photo_id == payload.photo_id).first()
    if not exists:
        count = db.query(AlbumPhoto).filter(AlbumPhoto.album_id == album_id).count()
        db.add(AlbumPhoto(album_id=album_id, photo_id=payload.photo_id, display_order=count + 1))
        db.commit()
    return {"ok": True}

@router.delete("/albums/{album_id}/photos/{photo_id}")
def remove_photo_from_album(album_id: str, photo_id: str, db: Session = Depends(get_db)):
    db.query(AlbumPhoto).filter(AlbumPhoto.album_id == album_id,
                               AlbumPhoto.photo_id == photo_id).delete()
    db.commit()
    return {"ok": True}

@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    return {
        "admin_user": ADMIN_USER,
        "offline_timeout_seconds": OFFLINE_TIMEOUT_SECONDS,
        "max_upload_bytes": MAX_UPLOAD_BYTES,
        "allowed_mime": sorted(ALLOWED_MIME),
    }

@router.post("/backup")
def backup_database(db: Session = Depends(get_db)):
    from ..config import DB_PATH
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    dest = BACKUPS_DIR / f"frame-{stamp}.db"
    src_conn = db.connection().connection
    dst_conn = __import__("sqlite3").connect(str(dest))
    src_conn.backup(dst_conn)
    dst_conn.close()
    return {"backup_file": dest.name}

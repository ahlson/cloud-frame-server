import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session
from ..config import (
    PHOTOS_DIR, DEFAULT_HEARTBEAT_INTERVAL, OFFLINE_TIMEOUT_SECONDS,
)
from ..database import get_db
from ..models import Device, Photo, Command
from ..schemas import (
    DeviceRegisterIn, DeviceRegisterOut, HeartbeatIn, CommandsOut, CommandOut,
    PlaylistOut, PlaylistItem, CommandResultIn,
)
from ..security import hash_token, generate_device_token, verify_device_token

router = APIRouter(prefix="/api/device", tags=["device"])

def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

@router.post("/register", response_model=DeviceRegisterOut)
def register(payload: DeviceRegisterIn, db: Session = Depends(get_db)):
    if not payload.device_id or len(payload.device_id) > 128:
        raise HTTPException(status_code=400, detail="device_id 非法")
    token = generate_device_token()
    device = db.query(Device).filter(Device.device_id == payload.device_id).first()
    if device is None:
        device = Device(device_id=payload.device_id)
        db.add(device)
    device.device_name = payload.device_name
    device.chip_model = payload.chip_model
    device.firmware_version = payload.firmware_version
    device.mac_address = payload.mac_address
    device.capabilities = ",".join(payload.capabilities)
    device.token_hash = hash_token(token)
    device.online = False
    db.commit()
    return DeviceRegisterOut(
        device_id=payload.device_id,
        device_token=token,
        server_time=_now(),
        heartbeat_interval=DEFAULT_HEARTBEAT_INTERVAL,
    )

@router.post("/heartbeat")
def heartbeat(payload: HeartbeatIn, device: Device = Depends(verify_device_token), db: Session = Depends(get_db)):
    if payload.device_id != device.device_id:
        raise HTTPException(status_code=403, detail="device_id 与 token 不匹配")
    device.online = True
    device.last_heartbeat = _now()
    device.current_photo_id = payload.current_photo_id
    device.playback_status = payload.playback_status
    device.wifi_rssi = payload.wifi_rssi
    device.free_heap = payload.free_heap
    device.uptime = payload.uptime
    if payload.firmware_version:
        device.firmware_version = payload.firmware_version
    db.commit()
    pending = db.query(Command).filter(
        Command.device_id == device.device_id, Command.status == "pending"
    ).count()
    return {"ok": True, "server_time": _now(), "pending_commands": pending}

@router.get("/commands", response_model=CommandsOut)
def get_commands(device: Device = Depends(verify_device_token), db: Session = Depends(get_db)):
    rows = db.query(Command).filter(
        Command.device_id == device.device_id, Command.status == "pending"
    ).order_by(Command.created_at.asc()).all()
    cmds = []
    for c in rows:
        photo_url = f"/api/device/photos/{c.photo_id}" if c.photo_id else None
        cmds.append(CommandOut(
            command_id=c.command_id,
            command_type=c.command_type,
            photo_id=c.photo_id,
            photo_url=photo_url,
            created_at=c.created_at,
        ))
    return CommandsOut(commands=cmds)

@router.get("/playlist", response_model=PlaylistOut)
def playlist(device: Device = Depends(verify_device_token), db: Session = Depends(get_db)):
    photos = db.query(Photo).order_by(Photo.created_at.asc(), Photo.photo_id.asc()).all()
    version = hashlib.sha256(
        ("|".join(p.photo_id for p in photos)).encode("utf-8")
    ).hexdigest()[:14]
    items = [PlaylistItem(
        photo_id=p.photo_id,
        download_url=f"/api/device/photos/{p.photo_id}",
        file_size=p.file_size,
        mime_type=p.mime_type,
        order=i + 1,
        sha256=p.sha256,
    ) for i, p in enumerate(photos)]
    return PlaylistOut(playlist_version=version, photos=items)

@router.get("/photos/{photo_id}")
def download_photo(photo_id: str, device: Device = Depends(verify_device_token), db: Session = Depends(get_db)):
    photo = db.query(Photo).filter(Photo.photo_id == photo_id).first()
    if not photo:
        raise HTTPException(status_code=404, detail="照片不存在")
    path = (PHOTOS_DIR / photo.filename).resolve()
    if PHOTOS_DIR.resolve() not in path.parents:
        raise HTTPException(status_code=400, detail="非法路径")
    if not path.is_file():
        raise HTTPException(status_code=404, detail="照片文件丢失")
    return FileResponse(
        path,
        media_type=photo.mime_type,
        headers={"X-Photo-SHA256": photo.sha256, "X-Photo-Id": photo.photo_id},
    )

@router.post("/command-result")
def command_result(payload: CommandResultIn, device: Device = Depends(verify_device_token), db: Session = Depends(get_db)):
    if payload.device_id != device.device_id:
        raise HTTPException(status_code=403, detail="device_id 与 token 不匹配")
    cmd = db.query(Command).filter(Command.command_id == payload.command_id).first()
    if not cmd:
        raise HTTPException(status_code=404, detail="指令不存在")
    if cmd.device_id != device.device_id:
        raise HTTPException(status_code=403, detail="不能操作其他设备的指令")
    if cmd.status == "pending":
        cmd.status = payload.status
        cmd.completed_at = _now()
        cmd.error_message = payload.error_message
        device.current_photo_id = payload.current_photo_id
        db.commit()
    return {"ok": True, "idempotent": True}

@router.post("/report-sync")
def report_sync(payload: dict, device: Device = Depends(verify_device_token), db: Session = Depends(get_db)):
    return {"ok": True, "received": payload}

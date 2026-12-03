import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
import jwt
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session
from .config import ADMIN_USER, ADMIN_PASSWORD, JWT_SECRET, JWT_EXPIRE_HOURS
from .database import get_db
from .models import Device

def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

def generate_device_token() -> str:
    return secrets.token_urlsafe(32)

def create_admin_token() -> str:
    payload = {
        "sub": ADMIN_USER,
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRE_HOURS),
        "role": "admin",
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")

def verify_admin_token(authorization: Optional[str] = Header(None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="未登录")
    token = authorization.split(" ", 1)[1]
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        if payload.get("role") != "admin":
            raise ValueError
        return payload
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="登录已过期或无效")

def verify_device_token(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
) -> Device:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="需要设备 token")
    token = authorization.split(" ", 1)[1]
    device = db.query(Device).filter(Device.token_hash == hash_token(token)).first()
    if not device:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="设备 token 无效")
    return device

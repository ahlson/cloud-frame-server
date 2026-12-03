import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from .database import Base

def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)

def new_id():
    return uuid.uuid4().hex

class Device(Base):
    __tablename__ = "devices"
    device_id = Column(String, primary_key=True)
    device_name = Column(String, default="")
    chip_model = Column(String, default="")
    firmware_version = Column(String, default="")
    mac_address = Column(String, default="")
    capabilities = Column(Text, default="[]")
    token_hash = Column(String, default="")
    online = Column(Boolean, default=False)
    last_heartbeat = Column(DateTime, nullable=True)
    current_photo_id = Column(String, nullable=True)
    playback_status = Column(String, default="stopped")
    wifi_rssi = Column(Integer, nullable=True)
    free_heap = Column(Integer, nullable=True)
    uptime = Column(Integer, default=0)
    registered_at = Column(DateTime, default=utcnow)
    commands = relationship("Command", back_populates="device", cascade="all, delete-orphan")

class Photo(Base):
    __tablename__ = "photos"
    photo_id = Column(String, primary_key=True)
    filename = Column(String, nullable=False)
    file_size = Column(Integer, default=0)
    mime_type = Column(String, default="")
    sha256 = Column(String, nullable=False, index=True)
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    albums = relationship("Album", secondary="album_photos", back_populates="photos")

class Album(Base):
    __tablename__ = "albums"
    album_id = Column(String, primary_key=True, default=new_id)
    name = Column(String, nullable=False)
    description = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)
    photos = relationship("Photo", secondary="album_photos", back_populates="albums")

class AlbumPhoto(Base):
    __tablename__ = "album_photos"
    album_id = Column(String, ForeignKey("albums.album_id"), primary_key=True)
    photo_id = Column(String, ForeignKey("photos.photo_id"), primary_key=True)
    display_order = Column(Integer, default=0)

class Command(Base):
    __tablename__ = "commands"
    command_id = Column(String, primary_key=True, default=new_id)
    device_id = Column(String, ForeignKey("devices.device_id"), nullable=False)
    command_type = Column(String, nullable=False)
    photo_id = Column(String, nullable=True)
    status = Column(String, default="pending", index=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow, index=True)
    completed_at = Column(DateTime, nullable=True)
    device = relationship("Device", back_populates="commands")

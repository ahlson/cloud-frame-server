from datetime import datetime
from typing import Optional, List, Any
from pydantic import BaseModel, Field

class DeviceRegisterIn(BaseModel):
    device_id: str
    device_name: str = ""
    chip_model: str = ""
    firmware_version: str = ""
    mac_address: str = ""
    capabilities: List[str] = []

class DeviceRegisterOut(BaseModel):
    device_id: str
    device_token: str
    server_time: datetime
    heartbeat_interval: int

class HeartbeatIn(BaseModel):
    device_id: str
    current_photo_id: Optional[str] = None
    playback_status: str = "playing"
    wifi_rssi: Optional[int] = None
    free_heap: Optional[int] = None
    uptime: Optional[int] = None
    firmware_version: Optional[str] = None

class CommandOut(BaseModel):
    command_id: str
    command_type: str
    photo_id: Optional[str] = None
    photo_url: Optional[str] = None
    created_at: datetime

class CommandsOut(BaseModel):
    commands: List[CommandOut]

class PlaylistItem(BaseModel):
    photo_id: str
    download_url: str
    file_size: int
    mime_type: str
    order: int
    sha256: str

class PlaylistOut(BaseModel):
    playlist_version: str
    photos: List[PlaylistItem]

class CommandResultIn(BaseModel):
    command_id: str
    device_id: str
    status: str = Field(pattern="^(success|failed)$")
    current_photo_id: Optional[str] = None
    error_message: Optional[str] = None

class AdminLoginIn(BaseModel):
    username: str
    password: str

class AdminLoginOut(BaseModel):
    access_token: str
    token_type: str = "bearer"

class CreateCommandIn(BaseModel):
    device_id: str
    command_type: str = Field(pattern="^(SET_PHOTO|NEXT|PREVIOUS|PAUSE|RESUME|SYNC_PLAYLIST)$")
    photo_id: Optional[str] = None

class AlbumIn(BaseModel):
    name: str
    description: str = ""

class AlbumAddPhotoIn(BaseModel):
    photo_id: str

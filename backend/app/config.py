import os
from pathlib import Path

BASE_DIR = Path(os.getenv("APP_DATA_DIR", "/app/data"))
PHOTOS_DIR = BASE_DIR / "photos"
THUMBNAILS_DIR = BASE_DIR / "thumbnails"
TEMP_DIR = BASE_DIR / "temp"
BACKUPS_DIR = BASE_DIR / "backups"
DATABASE_DIR = BASE_DIR / "database"
DB_PATH = DATABASE_DIR / "frame.db"

for d in (PHOTOS_DIR, THUMBNAILS_DIR, TEMP_DIR, BACKUPS_DIR, DATABASE_DIR):
    d.mkdir(parents=True, exist_ok=True)

ADMIN_USER = os.getenv("ADMIN_USER", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123456")
JWT_SECRET = os.getenv("JWT_SECRET", "remote-frame-test-secret-change-me")
JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", "72"))

OFFLINE_TIMEOUT_SECONDS = int(os.getenv("OFFLINE_TIMEOUT_SECONDS", "45"))
DEFAULT_HEARTBEAT_INTERVAL = int(os.getenv("DEFAULT_HEARTBEAT_INTERVAL", "15"))

ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp", "image/gif"}
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(20 * 1024 * 1024)))

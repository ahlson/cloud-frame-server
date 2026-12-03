from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .database import init_db
from .routers import device, admin

# admin.public_router 包含登录接口（无认证依赖），须在 admin.router 之前注册

init_db()

app = FastAPI(
    title="ESP32-S3 云端电子相框 API",
    description="真实硬件接入的网络电子相框管理系统",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(device.router)
app.include_router(admin.public_router)
app.include_router(admin.router)

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "frame-api"}

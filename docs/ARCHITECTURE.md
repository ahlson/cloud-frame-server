# ESP32-S3 云端电子相框 — 真实设备架构

## 1. 总体链路

```
ESP32-S3 (STA Wi-Fi, 192.168.2.230)
        │  HTTP REST (轮询)
        ▼
VPS 192.168.2.177:18080  (Nginx)
        │  /api/* → frame-api (FastAPI)
        │  /      → frame-web (React 静态)
        ▼
SQLite (/opt/remote-frame-test/data/database/frame.db)
照片     (/opt/remote-frame-test/data/photos/)
缩略图   (/opt/remote-frame-test/data/thumbnails/)
```

## 2. 技术选型（依据 VPS 实际资源）

| 层 | 选型 | 理由 |
|---|---|---|
| VPS | Alpine Linux 3.24.1, x86_64, 2核, 1.9G 内存, 22.2G 可用 | 第一阶段实测 |
| 后端 | FastAPI (Python 3.12-alpine 容器) | 轻量、异步、原生 OpenAPI 文档 |
| 数据库 | SQLite（SQLAlchemy） | 2核/1.9G 资源偏紧；单实例测试足够；零端口暴露 |
| 前端 | React 18 + TypeScript (Vite 构建静态产物) | Windows 本地构建，VPS 只托管静态文件 |
| 反代 | Nginx (alpine) | 统一入口 18080，反代 API 与静态资源 |
| 固件 | ESP-IDF 5.5.5，ESP32-S3 N16R8 | 真实硬件，COM4 下载口，STA 静态 IP |
| 协议 | HTTP/HTTPS REST + 设备 token | 第一版轮询，兼容后续 WebSocket/MQTT 升级 |

## 3. 端口与网络

- 对外仅开放：`192.168.2.177:18080`（Nginx）
- 数据库不映射任何外部端口
- 不开放调试端口，不修改防火墙，不触碰现有 8000 端口业务
- ESP32-S3：STA 模式，静态 IP 192.168.2.230，网关 192.168.2.1，DNS 223.5.5.5
- 设备轮询间隔：心跳 15s，指令轮询 5s（可服务端下发调整）

## 4. 持久化目录

```
/opt/remote-frame-test/
├── data/photos/        原图（SHA256 命名）
├── data/thumbnails/    缩略图
├── data/temp/          下载临时文件（原子替换）
├── data/backups/       数据库备份
└── data/database/frame.db
```

## 5. 设备通信协议（摘要，详见 DEVICE-PROTOCOL.md）

| 端点 | 方法 | 说明 |
|---|---|---|
| /api/device/register | POST | 注册，返回 device_token（每设备独立） |
| /api/device/heartbeat | POST | 心跳，更新在线状态/运行数据 |
| /api/device/commands | GET | 轮询待执行指令（含幂等 command_id） |
| /api/device/playlist | GET | 获取照片列表与下载地址 |
| /api/device/photos/{photo_id} | GET | 下载照片（token 校验 + SHA256 头） |
| /api/device/command-result | POST | 上报指令执行结果 |

## 6. 管理后台功能

登录 / 仪表盘 / 照片管理 / 相册管理 / 设备管理 / 设备详情 / 播放控制 / 系统设置，简体中文，适配 Windows/iPhone/iPad。

## 7. 安全约束

- 每设备独立 token，Token 不写日志；匿名设备无法修改他人状态
- 照片上传限制 MIME 与大小，路径穿越防护（仅 basename + SHA256 命名）
- 指令唯一 ID + 幂等处理；离线指令保留
- 不暴露调试端口，不映射数据库端口
- 容器限制内存与日志大小

## 8. 明确不部署（第一版）

MQTT、Redis、Cloudflare Tunnel、公网域名、OTA、Immich、WebSocket。
后续升级不得破坏第一版 REST 协议兼容性。

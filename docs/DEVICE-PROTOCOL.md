# 统一设备 API 协议 v1

真实 ESP32-S3 固件与云端必须使用本协议。Base URL: `http://192.168.2.177:18080`

所有设备请求（除 register）必须携带 Header：`Authorization: Bearer <device_token>`

## 1. 设备注册

`POST /api/device/register`

请求：
```json
{
  "device_id": "esp32s3-8C45988A2944",
  "device_name": "客厅相框",
  "chip_model": "ESP32-S3",
  "firmware_version": "1.0.0",
  "mac_address": "8C:45:98:8A:29:44",
  "capabilities": ["wifi", "littlefs", "8mb_psram"]
}
```

响应：
```json
{
  "device_id": "esp32s3-8C45988A2944",
  "device_token": "<32+ 字节安全随机 token>",
  "server_time": "2026-12-03T01:00:00Z",
  "heartbeat_interval": 15
}
```
token 用 `secrets.token_urlsafe(32)` 生成，数据库仅存 SHA256 哈希（可选：存明文供设备回显场景，本版存哈希）。重复注册同一 device_id 时轮换 token 并作废旧 token。

## 2. 设备心跳

`POST /api/device/heartbeat`

请求：
```json
{
  "device_id": "esp32s3-8C45988A2944",
  "current_photo_id": "a1b2c3...",
  "playback_status": "playing",
  "wifi_rssi": -55,
  "free_heap": 123456,
  "uptime": 3600,
  "firmware_version": "1.0.0"
}
```
响应：
```json
{"ok": true, "server_time": "2026-12-03T01:00:00Z", "pending_commands": 2}
```
服务器更新：online=True、last_heartbeat、current_photo_id、playback_status、rssi、free_heap、uptime。

## 3. 获取播放指令

`GET /api/device/commands`

响应：
```json
{
  "commands": [
    {
      "command_id": "cmd-uuid",
      "command_type": "SET_PHOTO",
      "photo_id": "a1b2c3...",
      "photo_url": "/api/device/photos/a1b2c3...",
      "created_at": "2026-12-03T01:00:00Z"
    }
  ]
}
```
支持类型：SET_PHOTO / NEXT / PREVIOUS / PAUSE / RESUME / SYNC_PLAYLIST。
服务器返回该设备未确认（未收到 command-result）的指令，按 created_at 升序；设备上报结果后标记完成（幂等）。

## 4. 获取播放列表

`GET /api/device/playlist`

响应：
```json
{
  "playlist_version": "20261203010000",
  "photos": [
    {
      "photo_id": "a1b2c3...",
      "download_url": "/api/device/photos/a1b2c3...",
      "file_size": 245678,
      "mime_type": "image/jpeg",
      "order": 1,
      "sha256": "..."
    }
  ]
}
```

## 5. 照片下载

`GET /api/device/photos/{photo_id}`

- 需 Bearer token
- 响应体为原图字节；Header 含 `X-Photo-SHA256`、`Content-Length`、`Content-Type`
- 设备要求：下载到 temp 文件 → 计算 SHA256 比对 → 原子 rename 到最终路径；失败重试 3 次

## 6. 指令结果反馈

`POST /api/device/command-result`

请求：
```json
{
  "command_id": "cmd-uuid",
  "device_id": "esp32s3-8C45988A2944",
  "status": "success",
  "current_photo_id": "a1b2c3...",
  "error_message": null
}
```
响应：`{"ok": true}`

## 7. 管理端指令接口（需管理员登录）

- `POST /api/admin/commands` body: `{device_id, command_type, photo_id?}` → 创建指令（唯一 command_id）
- `GET /api/admin/devices` → 设备列表（在线状态、最后心跳、当前照片、RSSI、运行时长）
- `GET /api/admin/devices/{id}` → 设备详情
- `GET /api/admin/photos` / `POST` / `DELETE /api/admin/photos/{id}` → 照片管理
- `POST /api/admin/albums` 等 → 相册管理
- `POST /api/admin/auth/login` → 登录，返回 JWT

## 8. 安全

- 设备 token 独立，不写日志；管理 JWT 独立
- 上传限制：image/jpeg、image/png、image/webp、image/gif；单文件 ≤ 20MB
- 下载路径只允许 SHA256 文件名，禁止路径穿越
- 指令 command_id UUID 唯一；重复上报同一 command_id 幂等
- 设备离线（>45s 无心跳）标记 offline，指令保留等待重连

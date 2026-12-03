# 部署、备份与恢复

## 部署信息
- 访问地址：http://192.168.2.177:18080/
- API 文档：http://192.168.2.177:18080/docs
- 管理账号：见 `/opt/remote-frame-test/.env`（ADMIN_USER / ADMIN_PASSWORD）
- 项目路径（VPS）：/opt/remote-frame-test/
- 本地开发路径（Windows）：C:\ESP32\remote-frame-test\

## 服务与端口
- frame-nginx：192.168.2.177:18080 → 80（唯一对外端口）
- frame-api：仅容器内 8000，不对外映射
- 数据库：SQLite，不映射端口
- 现有业务 douyin-chat-export（8000）未受影响

## 容器资源限制
- frame-api：内存上限 512MB，日志 10MB×3
- frame-nginx：内存上限 256MB，日志 10MB×3

## 持久化目录
```
data/database/frame.db     SQLite 数据库
data/photos/<sha256>.jpg   原图
data/thumbnails/<sha256>.jpg 缩略图
data/temp/                 上传临时文件
data/backups/              数据库备份
```

## 备份
方式一（API）：管理后台 → 系统设置 → 创建数据库备份
方式二（命令行）：
```
docker exec frame-api python -c "import sqlite3; src=sqlite3.connect('/app/data/database/frame.db'); dst=sqlite3.connect('/app/data/database/backups/manual.db'); src.backup(dst)"
```
备份文件落在 data/backups/，随项目目录持久保存。

## 恢复
1. 停止服务：`cd /opt/remote-frame-test && docker compose stop frame-api`
2. 将备份文件复制为 `data/database/frame.db`
3. 删除 `frame.db-wal` 和 `frame.db-shm`（若存在）
4. 启动服务：`docker compose start frame-api`

## 更新部署
1. Windows 本地修改代码后，用 SFTP 上传改动文件到 VPS 对应路径
2. 后端改动：`cd /opt/remote-frame-test && docker compose up -d --build frame-api`
3. 前端改动：`npm run build` 后上传 `frontend/dist/` 到 VPS 同名目录（nginx 自动读取）

## 注意事项
- 禁止对本机已有其他容器执行 stop/rm/prune
- 不要修改防火墙与 SSH 配置
- 设备 token 与管理 JWT 分离，token 不写日志

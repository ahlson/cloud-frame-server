#!/usr/bin/env python3
"""真实 ESP32-S3 设备联调测试（通过云端 API 验证，不依赖模拟设备）。

凭据从环境变量 FRAME_ADMIN_USER / FRAME_ADMIN_PASSWORD 读取（运行时注入，不写文件）。
用法：设置环境变量后 python integration_test.py
"""
import json, os, time, base64, urllib.request
from pathlib import Path

BASE = "http://" + os.environ.get("FRAME_HOST", "FRAME_HOST_HERE") + ":18080"
DEVICE_ID = "esp32s3-8C45988A2944"

# 禁用系统代理，避免局域网请求被代理拦截返回 403
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

def call(path, method="GET", body=None, token=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"}
    if token: headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with opener.open(req, timeout=15) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        return e.code, (json.loads(raw) if raw else {})

def main():
    user = os.environ.get("FRAME_ADMIN_USER", "admin")
    passwd = os.environ.get("FRAME_ADMIN_PASSWORD", "")
    if not passwd:
        print("ERROR: 请先设置环境变量 FRAME_ADMIN_PASSWORD"); return
    code, r = call("/api/admin/auth/login", "POST", {"username": user, "password": passwd})
    assert code == 200, f"登录失败 {code} {r}"
    token = r["access_token"]
    print("[PASS] 管理后台登录")
    results = []

    def check(name, cond, detail=""):
        status = "PASS" if cond else "FAIL"
        print(f"[{status}] {name} {detail}")
        results.append((name, status, detail))

    # 测试1：设备注册
    code, devs = call("/api/admin/devices", token=token)
    dev = next((d for d in devs if d["device_id"] == DEVICE_ID), None)
    check("测试1 设备注册", code == 200 and dev is not None,
          f"device_id={DEVICE_ID} found={dev is not None}")

    # 测试2：心跳在线
    if dev:
        check("测试2 心跳在线", dev["online"] is True,
              f"online={dev['online']} rssi={dev['wifi_rssi']} uptime={dev['uptime']}s")
        check("测试2 心跳时间", dev["last_heartbeat"] is not None,
              f"last_heartbeat={dev['last_heartbeat']}")

    # 测试4：照片上传
    from PIL import Image
    from io import BytesIO
    img = Image.new("RGB", (64, 64), (220, 60, 60))
    buf = BytesIO()
    img.save(buf, format="JPEG")
    raw = buf.getvalue()
    boundary = "----frame" + str(int(time.time()))
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"test.jpg\"\r\n"
            f"Content-Type: image/jpeg\r\n\r\n").encode() + raw + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(BASE + "/api/admin/photos/upload", data=body, method="POST",
                                 headers={"Authorization": "Bearer " + token,
                                          "Content-Type": f"multipart/form-data; boundary={boundary}"})
    photo_id = None
    try:
        with opener.open(req, timeout=20) as resp:
            up = json.loads(resp.read().decode())
        photo_id = up["photo_id"]
        check("测试4 照片上传", True, f"photo_id={photo_id[:16]}...")
    except Exception as e:
        check("测试4 照片上传", False, str(e)[:80])

    # 测试5：远程切换
    if photo_id:
        code, cmd = call("/api/admin/commands", "POST",
                         {"device_id": DEVICE_ID, "command_type": "SET_PHOTO", "photo_id": photo_id}, token)
        check("测试5 下发 SET_PHOTO", code == 200, f"command_id={str(cmd.get('command_id','?'))[:12]}")
        for _ in range(6):
            time.sleep(3)
            code, detail = call(f"/api/admin/devices/{DEVICE_ID}", token=token)
            cur = detail.get("device", {}).get("current_photo_id")
            if cur == photo_id: break
        check("测试5 设备执行并上报", cur == photo_id, f"current_photo_id={str(cur)[:16]}")

    # 测试6：暂停/恢复
    for t in ("PAUSE", "RESUME"):
        code, _ = call("/api/admin/commands", "POST",
                       {"device_id": DEVICE_ID, "command_type": t}, token)
        check(f"测试6 下发 {t}", code == 200)

    passed = sum(1 for _, s, _ in results if s == "PASS")
    print(f"\n===== 结果: {passed}/{len(results)} 通过 =====")
    with open(Path(__file__).parent / "integration-report.txt", "w", encoding="utf-8") as f:
        f.write(f"联调测试时间: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"设备: {DEVICE_ID} (真实 ESP32-S3 硬件)\n")
        for name, status, detail in results:
            f.write(f"[{status}] {name} {detail}\n")
        f.write(f"总计 {passed}/{len(results)} 通过\n")

if __name__ == "__main__":
    import urllib.error
    main()

"""下发 SET_PHOTO 指令触发设备下载照片（凭据从环境变量注入）。"""
import os, json, urllib.request
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
BASE = "http://" + os.environ.get("FRAME_HOST", "FRAME_HOST_HERE") + ":18080"

def call(path, method="GET", body=None, token=None):
    data = json.dumps(body).encode() if body is not None else None
    h = {"Content-Type": "application/json"}
    if token: h["Authorization"] = "Bearer " + token
    req = urllib.request.Request(BASE + path, data=data, headers=h, method=method)
    with opener.open(req, timeout=15) as r:
        raw = r.read().decode()
        return json.loads(raw) if raw else {}

token = call("/api/admin/auth/login", "POST",
             {"username": os.environ.get("FRAME_ADMIN_USER", "admin"),
              "password": os.environ["FRAME_ADMIN_PASSWORD"]})["access_token"]
photos = call("/api/admin/photos", token=token)
pid = photos[0]["photo_id"]
cmd = call("/api/admin/commands", "POST",
           {"device_id": "esp32s3-8C45988A2944", "command_type": "SET_PHOTO", "photo_id": pid}, token)
print("SET_PHOTO command_id=%s photo_id=%s" % (cmd.get("command_id", "?")[:12], pid[:12]))

# -*- coding: utf-8 -*-
"""把钉钉用户的 Grafana 登录名改成显示名，个人菜单就不再露出 unionId。
Jenkins 仍读 preferred_username（unionId），只改 Grafana 的 login 属性。
"""
import json
import time
import urllib.request
import urllib.error
import base64

import paramiko

HOST = "10.0.30.155"
COMPOSE = "/data/stacks/grafana/docker-compose.yaml"
OLD = "GF_AUTH_GENERIC_OAUTH_LOGIN_ATTRIBUTE_PATH=preferred_username"
NEW = "GF_AUTH_GENERIC_OAUTH_LOGIN_ATTRIBUTE_PATH=name"

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username="kerr", password="hdfs@100.com", timeout=20)
sftp = c.open_sftp()
with sftp.file(COMPOSE, "r") as f:
    text = f.read().decode("utf-8")
if OLD not in text and NEW not in text:
    raise SystemExit("compose missing login attribute path")
if OLD in text:
    text = text.replace(OLD, NEW, 1)
    with sftp.file(COMPOSE, "w") as f:
        f.write(text)
    print("compose updated")
else:
    print("compose already uses name")
sftp.close()


def run(cmd, timeout=180):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    out = o.read().decode("utf-8", "replace")
    err = e.read().decode("utf-8", "replace")
    return o.channel.recv_exit_status(), out, err


code, out, err = run("cd /data/stacks/grafana && docker compose up -d")
print((out + err).strip()[-400:])
print("compose exit", code)
c.close()

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
auth = base64.b64encode(b"admin:34125789").decode()


def api(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        "http://%s:3002%s" % (HOST, path),
        data=data,
        method=method,
        headers={"Authorization": "Basic " + auth, "Content-Type": "application/json"},
    )
    try:
        with opener.open(req, timeout=30) as r:
            raw = r.read().decode()
            return r.status, json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]


for i in range(20):
    try:
        st, _ = api("GET", "/api/health")
        if st == 200:
            print("grafana up")
            break
    except Exception as ex:
        print("wait", i, type(ex).__name__)
    time.sleep(3)

# 钉钉用户：登录名改成显示名。unionId 仍留在 user_auth，不放到个人菜单。
st, users = api("GET", "/api/users")
print("users", st)
for u in users:
    if "Generic OAuth" not in (u.get("authLabels") or []):
        continue
    st, full = api("GET", "/api/users/%s" % u["id"])
    name = (full.get("name") or "").strip()
    login = full.get("login") or ""
    if not name or login == name:
        print("skip", u["id"], name, login)
        continue
    st, resp = api("PUT", "/api/users/%s" % u["id"], {
        "name": name,
        "email": full.get("email") or "",
        "login": name,
    })
    print("update", u["id"], login, "->", name, st, resp if st >= 400 else "ok")
    st, full = api("GET", "/api/users/%s" % u["id"])
    print(" now", full.get("login"), full.get("name"))

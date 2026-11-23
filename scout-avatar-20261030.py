# -*- coding: utf-8 -*-
"""侦察：Grafana 头像机制 + OIDC 桥源码位置"""
import hashlib
import json
import urllib.request
import base64

import paramiko

GRAFANA = "http://10.0.30.155:3002"
AUTH = base64.b64encode(b"admin:34125789").decode()
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def get(path):
    req = urllib.request.Request(GRAFANA + path, headers={"Authorization": "Basic " + AUTH})
    with opener.open(req, timeout=30) as r:
        return r.status, r.headers, r.read()


# ---------- 1) avatar hash 与 email 哈希比对 ----------
print("=== 1) avatar hash 来源验证 ===")
st, h, body = get("/api/users")
users = json.loads(body)
for u in users:
    email = u.get("email", "")
    h_md5 = hashlib.md5(email.encode()).hexdigest()
    h_sha = hashlib.sha256(email.encode()).hexdigest()
    avatar = (u.get("avatarUrl") or "").replace("/avatar/", "")
    print("  %-12s avatar=%s md5(email)=%s sha256(email)=%s" % (
        u.get("login", "?")[:12], avatar[:16], h_md5[:16], h_sha[:16]))

# ---------- 2) /avatar/ 端点行为 ----------
print("\n=== 2) /avatar/ 端点行为 ===")
kerr_hash = None
for u in users:
    if u.get("login") == "s3ssp7qlzglqn5hfoil1cqieie":
        kerr_hash = u["avatarUrl"].replace("/avatar/", "")
try:
    st, h, body = get("/avatar/" + kerr_hash)
    print("  GET /avatar/<kerr> -> %s, Content-Type=%s, len=%d" % (
        st, h.get("Content-Type"), len(body)))
    print("  headers:", dict(h))
except Exception as e:
    print("  fail:", e)

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=15)


def run(cmd, timeout=60):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode("utf-8", "replace"), e.read().decode("utf-8", "replace")


# ---------- 3) grafana.ini 里的 avatar/picture 配置项 ----------
out, _ = run("docker exec grafana sh -c \"grep -inE 'avatar|picture|gravatar' /etc/grafana/grafana.ini\"")
print("\n=== 3) grafana.ini avatar/picture 配置（含注释默认值） ===")
print(out.strip()[:2000] or "(无)")

# ---------- 4) OIDC 桥源码查找 ----------
out, _ = run("ls -la /data/stacks/jenkins-dingtalk-oidc/ 2>/dev/null")
print("\n=== 4) /data/stacks/jenkins-dingtalk-oidc/ ===")
print(out.strip()[:600])
out, _ = run("find /home/kerr /home/hadoop -maxdepth 3 -iname '*dingtalk*' -o -maxdepth 3 -iname '*oidc*' 2>/dev/null | head -20")
print("\n  home 下 dingtalk/oidc 相关：")
print(out.strip()[:800] or "(无)")
out, _ = run("docker inspect jenkins-dingtalk-oidc --format '{{json .Config.Labels}}'")
print("\n  容器 labels：")
print(out.strip()[:500])
out, _ = run("docker inspect jenkins-dingtalk-oidc --format '{{json .Config.Image}}'")
print("  镜像:", out.strip())
c.close()

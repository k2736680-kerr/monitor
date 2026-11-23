# -*- coding: utf-8 -*-
"""换上会重读头像映射的二进制，并核对 Grafana 拉到的是钉钉图。"""
import hashlib
import time
import urllib.request

import paramiko

HOST = "10.0.30.155"
LOCAL_BIN = r"D:\AutoTestTools\Projects\监控\jenkins-dingtalk-oidc.linux"
REMOTE_BIN = "/data/stacks/jenkins-dingtalk-oidc/jenkins-dingtalk-oidc"

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username="kerr", password="hdfs@100.com", timeout=20)


def run(cmd, timeout=120):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    out = o.read().decode("utf-8", "replace")
    err = e.read().decode("utf-8", "replace")
    code = o.channel.recv_exit_status()
    return code, out, err


sftp = c.open_sftp()
sftp.put(LOCAL_BIN, REMOTE_BIN + ".new")
sftp.close()
code, out, err = run(
    "mv %s.new %s && chmod 755 %s && cd /data/stacks/jenkins-dingtalk-oidc && docker compose up -d --force-recreate" % (REMOTE_BIN, REMOTE_BIN, REMOTE_BIN)
)
print((out + err).strip()[-500:])
print("recreate exit", code)
time.sleep(2)
code, out, err = run("curl -sS -m 5 http://127.0.0.1:39323/healthz; echo; docker logs jenkins-dingtalk-oidc --since 1m 2>&1 | head -5")
print(out.strip())
c.close()

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
auth = urllib.request.HTTPBasicAuthHandler()
# 不用密码管理器，直接 header
import base64
token = base64.b64encode(b"admin:34125789").decode()

def fetch(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with opener.open(req, timeout=20) as r:
            body = r.read()
            return r.status, r.headers.get("Content-Type"), len(body), body[:4]
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type") if e.headers else "", 0, b""

import urllib.error
for email in ("kerr@moyoung.com", "ads@moyoung.com"):
    h = hashlib.sha256(email.encode()).hexdigest()
    st, ct, n, magic = fetch("http://10.0.30.155:39323/avatar/" + h)
    print("bridge", email, st, ct, n, magic)
    st, ct, n, magic = fetch(
        "http://10.0.30.155:3002/avatar/" + h,
        {"Authorization": "Basic " + token},
    )
    print("grafana", email, st, ct, n, magic)

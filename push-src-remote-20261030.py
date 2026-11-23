# -*- coding: utf-8 -*-
"""把 OIDC 桥源码放到 10.0.30.155，并用服务器上的 Go 重新编译替换。"""
import paramiko

HOST_DIR = "/data/stacks/jenkins-dingtalk-oidc"
SRC = r"D:\AutoTestTools\Projects\jenkins自动化\jenkins-dingtalk-oidc"
BUILD_SH = """#!/bin/bash
set -euo pipefail
cd /data/stacks/jenkins-dingtalk-oidc/src
export CGO_ENABLED=0
export GOOS=linux
export GOARCH=amd64
go build -o /tmp/jenkins-dingtalk-oidc.new .
install -m 755 /tmp/jenkins-dingtalk-oidc.new /data/stacks/jenkins-dingtalk-oidc/jenkins-dingtalk-oidc
rm -f /tmp/jenkins-dingtalk-oidc.new
echo SERVER_BUILD_OK
"""

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=20)
sftp = c.open_sftp()
try:
    sftp.mkdir(HOST_DIR + "/src")
except IOError:
    pass
for name in ("main.go", "go.mod", "README.md"):
    sftp.put(SRC + "\\" + name, HOST_DIR + "/src/" + name)
with sftp.file(HOST_DIR + "/build.sh", "w") as f:
    f.write(BUILD_SH)
sftp.close()


def run(cmd, timeout=180):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    out = o.read().decode("utf-8", "replace")
    err = e.read().decode("utf-8", "replace")
    return o.channel.recv_exit_status(), out, err


code, out, err = run("go version; chmod +x %s/build.sh && %s/build.sh" % (HOST_DIR, HOST_DIR))
print("BUILD", code)
print(out.strip())
print(err.strip()[-800:])
if code != 0:
    raise SystemExit(1)

code, out, err = run(
    "cd %s && docker compose up -d --force-recreate && sleep 1 && "
    "docker logs jenkins-dingtalk-oidc --since 30s 2>&1 | head -8 && "
    "python3 -c \"import json,urllib.request; d=json.load(open('%s/data/avatars.json')); h=next(iter(d)); r=urllib.request.urlopen('http://127.0.0.1:39323/avatar/'+h, timeout=10); print('avatar', r.status, r.headers.get('Content-Type'), len(r.read()))\""
    % (HOST_DIR, HOST_DIR)
)
print("RESTART", code)
print(out.strip())
print(err.strip()[-400:])
c.close()

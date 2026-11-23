# -*- coding: utf-8 -*-
"""部署钉钉头像：换 OIDC 桥、回填已有用户、Grafana gravatar_url。"""
import json
import sqlite3
import time
import urllib.request

import paramiko

HOST = "10.0.30.155"
LOCAL_BIN = r"D:\AutoTestTools\Projects\监控\jenkins-dingtalk-oidc.linux"
LOCAL_DB = r"D:\AutoTestTools\Projects\监控\grafana-avatar.db"
REMOTE_DIR = "/data/stacks/jenkins-dingtalk-oidc"
REMOTE_BIN = REMOTE_DIR + "/jenkins-dingtalk-oidc"

OIDC_COMPOSE = """services:
  jenkins-dingtalk-oidc:
    image: jenkins-dingtalk-oidc:local
    container_name: jenkins-dingtalk-oidc
    network_mode: host
    restart: unless-stopped
    env_file:
      - .env
    environment:
      - AVATAR_STORE=/var/lib/jenkins-dingtalk-oidc/avatars.json
    volumes:
      - ./jenkins-dingtalk-oidc:/usr/local/bin/jenkins-dingtalk-oidc:ro
      - ./data:/var/lib/jenkins-dingtalk-oidc
"""

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username="kerr", password="hdfs@100.com", timeout=20)


def run(cmd, timeout=180):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    out = o.read().decode("utf-8", "replace")
    err = e.read().decode("utf-8", "replace")
    code = o.channel.recv_exit_status()
    return code, out, err


print("=== backup + upload binary ===")
code, out, err = run(
    "cp -n %s %s.bak-20261030 && ls -la %s %s.bak-20261030" % (REMOTE_BIN, REMOTE_BIN, REMOTE_BIN, REMOTE_BIN)
)
print(out.strip() or err.strip(), "exit", code)

sftp = c.open_sftp()
sftp.put(LOCAL_BIN, REMOTE_BIN + ".new")
sftp.close()
code, out, err = run("mv %s.new %s && chmod 755 %s && ls -la %s" % (REMOTE_BIN, REMOTE_BIN, REMOTE_BIN, REMOTE_BIN))
print(out.strip(), "exit", code)

print("=== compose ===")
sftp = c.open_sftp()
with sftp.file(REMOTE_DIR + "/docker-compose.yaml", "w") as f:
    f.write(OIDC_COMPOSE)
# grafana env
with sftp.file("/data/stacks/grafana/docker-compose.yaml", "r") as f:
    graf = f.read().decode("utf-8")
sftp.close()
if "GF_SECURITY_GRAVATAR_URL" not in graf:
    needle = "GF_AUTH_GENERIC_OAUTH_SKIP_ORG_ROLE_SYNC=true"
    if needle not in graf:
        raise SystemExit("grafana compose missing oauth line")
    graf = graf.replace(
        needle,
        needle + "\n            - GF_SECURITY_GRAVATAR_URL=http://127.0.0.1:39323/avatar",
        1,
    )
    sftp = c.open_sftp()
    with sftp.file("/data/stacks/grafana/docker-compose.yaml", "w") as f:
        f.write(graf)
    sftp.close()
    print("grafana compose: gravatar_url added")
else:
    print("grafana compose: gravatar_url already set")

print("=== recreate oidc ===")
code, out, err = run("cd %s && docker compose up -d" % REMOTE_DIR, timeout=180)
print(out.strip())
print(err.strip()[-800:])
print("exit", code)
time.sleep(2)
code, out, err = run("curl -sS -m 5 http://127.0.0.1:39323/healthz; echo; curl -sS -m 5 http://127.0.0.1:39323/.well-known/openid-configuration")
print(out.strip()[:500])

print("=== oauth users ===")
code, out, err = run("docker cp grafana:/var/lib/grafana/grafana.db /tmp/grafana-avatar.db && chmod 644 /tmp/grafana-avatar.db && ls -la /tmp/grafana-avatar.db")
print(out.strip() or err.strip(), "exit", code)
sftp = c.open_sftp()
sftp.get("/tmp/grafana-avatar.db", LOCAL_DB)
sftp.close()
con = sqlite3.connect(LOCAL_DB)
rows = list(con.execute(
    "SELECT u.email, a.auth_id, u.name FROM user_auth a JOIN user u ON u.id=a.user_id "
    "WHERE a.auth_module='oauth_generic_oauth'"
))
con.close()
print("oauth users:", [(email, name) for email, _, name in rows])
payload = json.dumps([{"unionId": auth_id, "email": email} for email, auth_id, _ in rows])

print("=== backfill ===")
stdin, stdout, stderr = c.exec_command(
    "docker exec -i jenkins-dingtalk-oidc /usr/local/bin/jenkins-dingtalk-oidc backfill",
    timeout=120,
)
stdin.write(payload)
stdin.channel.shutdown_write()
print(stdout.read().decode("utf-8", "replace"))
print(stderr.read().decode("utf-8", "replace"))

code, out, err = run("ls -la %s/data; python3 -c \"import json; d=json.load(open('%s/data/avatars.json')); print('mappings', len(d)); print('hosts', sorted({v.split('/')[2] for v in d.values()}))\" " % (REMOTE_DIR, REMOTE_DIR))
print(out.strip() or err.strip())

print("=== recreate grafana ===")
code, out, err = run("cd /data/stacks/grafana && docker compose up -d", timeout=180)
print((out + err).strip()[-600:])
print("exit", code)

# 等 Grafana 起来
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
for i in range(20):
    try:
        with opener.open("http://10.0.30.155:3002/api/health", timeout=5) as r:
            print("grafana health", r.status, r.read()[:80])
            break
    except Exception as ex:
        print("wait", i, type(ex).__name__)
        time.sleep(3)
else:
    print("grafana did not become healthy")

c.close()
print("deploy script done")

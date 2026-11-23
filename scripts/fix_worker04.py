#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fix_worker04.py — 跳板(155)双跳修复 worker-04(10.0.30.54) 两个 Exited 采集容器
- 前置确认: 155 上 ray-head 容器是否活着(GCS 6379 在听)
- 动作: docker start node-exporter worker-04 (经 sudo)
- 验证: docker ps 状态 + 端口监听
凭据与跳板规则见 项目理解.md §1.1 / ~/.workbuddy/MEMORY.md
"""
import paramiko, time, socket, json, urllib.request

JUMP = "10.0.30.155"
TARGET = "10.0.30.54"
USER = "hadoop"
PASS = "hdfs@100.com"

def ssh_connect(host, via=None):
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    if via:
        transport = via.get_transport()
        chan = transport.open_channel("direct-tcpip", (host, 22), (JUMP, 22))
        c.connect(TARGET, username=USER, password=PASS, sock=chan, timeout=20)
    else:
        c.connect(host, username=USER, password=PASS, timeout=20)
    return c

def run(c, cmd):
    stdin, stdout, stderr = c.exec_command(cmd, timeout=40)
    out = stdout.read().decode("utf-8", "replace")
    err = stderr.read().decode("utf-8", "replace")
    return out, err

print("=== 1) 跳板机登录 ===")
jump = ssh_connect(JUMP)
print(run(jump, "echo OK")[0].strip())

print("\n=== 2) 前置确认: 155 上 ray-head 是否活着 (GCS 6379) ===")
out, err = run(jump, "echo %s | sudo -S docker ps --filter name=ray-head --format 'table {{.Names}}\\t{{.Status}}'" % PASS)
print(out.strip())
# 探 6379
s = socket.socket(); s.settimeout(3)
r = s.connect_ex((JUMP, 6379)); s.close()
print("GCS 155:6379 ->", "OPEN" if r == 0 else "CLOSED/REFUSED")

print("\n=== 3) 双跳到 worker-04 ===")
tgt = ssh_connect(TARGET, via=jump)
print(run(tgt, "echo OK")[0].strip())

print("\n=== 4) docker start 两个容器 ===")
out, err = run(tgt, "echo %s | sudo -S docker start node-exporter worker-04" % PASS)
print("start stdout:", out.strip())
if err.strip():
    print("start stderr:", err.strip())
time.sleep(10)

print("\n=== 5) 容器状态 ===")
out, _ = run(tgt, "echo %s | sudo -S docker ps -a --filter name=node-exporter --filter name=worker-04 --format 'table {{.Names}}\\t{{.Status}}\\t{{.Ports}}'" % PASS)
print(out.strip())

print("\n=== 6) 端口监听 (9100 node / 18082 ray) ===")
out, _ = run(tgt, "echo %s | sudo -S ss -tlnp 2>/dev/null | grep -E ':9100|:18082' || echo 'NO_LISTEN'" % PASS)
print(out.strip() or "NO_LISTEN")

tgt.close(); jump.close()

print("\n=== 7) 回 155 查 Prometheus up{worker-04} ===")
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
for job in ["node", "ray", "clickhouse"]:
    try:
        url = "http://%s:9090/api/v1/query?query=up{instance=\"worker-04\",job=\"%s\"}" % (JUMP, job)
        d = json.loads(opener.open(url, timeout=10).read().decode())
        res = d.get("data", {}).get("result", [])
        val = res[0]["value"][1] if res else "no_data"
        print(f"  job={job:11} up={val}")
    except Exception as e:
        print(f"  job={job:11} ERR {e}")
print("\nDONE")

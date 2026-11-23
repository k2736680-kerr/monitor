#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
inspect_worker04_broken.py — 只读取证 worker-04 docker 存储损坏情况
1) docker ps -a 全部容器状态(确认有无 Up 业务容器, 重启 daemon 会误伤)
2) df -h 磁盘(overlay 损坏常因磁盘满)
3) docker info 存储驱动
4) 抓取 node-exporter / worker-04 的完整 inspect -> 存项目 json(供 rm 后重建)
"""
import paramiko, json, os

JUMP = "10.0.30.155"; TARGET = "10.0.30.54"
USER = "hadoop"; PASS = "hdfs@100.com"
OUT = r"D:\AutoTestTools\Projects\监控\scripts\worker04_inspect"

def ssh(host, via=None):
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    if via:
        t = via.get_transport(); ch = t.open_channel("direct-tcpip", (host, 22), (JUMP, 22))
        c.connect(TARGET, username=USER, password=PASS, sock=ch, timeout=20)
    else:
        c.connect(host, username=USER, password=PASS, timeout=20)
    return c

def run(c, cmd):
    i, o, e = c.exec_command(cmd, timeout=40)
    return o.read().decode("utf-8","replace"), e.read().decode("utf-8","replace")

os.makedirs(OUT, exist_ok=True)
jump = ssh(JUMP)
tgt = ssh(TARGET, via=jump)

print("=== docker ps -a (全部容器) ===")
print(run(tgt, "echo %s | sudo -S docker ps -a --format 'table {{.Names}}\\t{{.Image}}\\t{{.Status}}'" % PASS)[0].strip())

print("\n=== df -h 磁盘 ===")
print(run(tgt, "echo %s | sudo -S df -h" % PASS)[0].strip())

print("\n=== docker info 存储 ===")
print(run(tgt, "echo %s | sudo -S docker info 2>/dev/null | grep -iE 'Storage Driver|Docker Root|Overlay|Data Space|Thin Pool'" % PASS)[0].strip())

print("\n=== 抓取两容器 inspect 存档 ===")
for name in ["node-exporter", "worker-04"]:
    out, err = run(tgt, "echo %s | sudo -S docker inspect %s" % (PASS, name))
    try:
        data = json.loads(out)
        path = os.path.join(OUT, name + ".json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        c = data[0]
        hc = c.get("HostConfig", {})
        print(f"\n--- {name} ---")
        print("  Image:", c.get("Config",{}).get("Image"))
        print("  Cmd:", c.get("Config",{}).get("Cmd"))
        print("  Env:", c.get("Config",{}).get("Env"))
        print("  NetworkMode:", hc.get("NetworkMode"))
        print("  PortBindings:", hc.get("PortBindings"))
        print("  Binds:", hc.get("Binds"))
        print("  RestartPolicy:", hc.get("RestartPolicy"))
        print("  saved ->", path)
    except Exception as ex:
        print(f"  {name} inspect FAIL: {ex}; stderr={err[:300]}")

tgt.close(); jump.close()
print("\nDONE")

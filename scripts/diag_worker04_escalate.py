#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""diag_worker04_escalate.py — 只读确认 docker 损坏层级 + ray 私有镜像是否可恢复"""
import paramiko

JUMP="10.0.30.155"; TARGET="10.0.30.54"; USER="hadoop"; PASS="hdfs@100.com"

def ssh(host, via=None):
    c=paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    if via:
        t=via.get_transport(); ch=t.open_channel("direct-tcpip",(host,22),(JUMP,22))
        c.connect(TARGET,username=USER,password=PASS,sock=ch,timeout=20)
    else:
        c.connect(host,username=USER,password=PASS,timeout=20)
    return c

def run(c,cmd):
    i,o,e=c.exec_command(cmd,timeout=60)
    return o.read().decode("utf-8","replace").strip(), e.read().decode("utf-8","replace").strip()

jump=ssh(JUMP); tgt=ssh(TARGET,via=jump)

# 1) daemon.json (看是否设了默认 runtime/namespace 导致 runc 报 time namespace)
print("=== /etc/docker/daemon.json (54) ===")
out,_=run(tgt,"echo %s | sudo -S cat /etc/docker/daemon.json 2>/dev/null || echo NO_DAEMON_JSON" % PASS)
print("  "+(out or "(空)"))

# 2) docker info 完整 (driver, runtimes, containers/images)
print("\n=== docker info 摘要 (54) ===")
out,_=run(tgt,"echo %s | sudo -S docker info 2>/dev/null | grep -iE 'Server Version|Storage Driver|containerd|Runtimes|Default Runtime|Images:|Containers:|WARNING' " % PASS)
print("  "+out.replace("\n","\n  "))

# 3) ray-cluster 镜像是否还在 54 本地
print("\n=== 54 本地 ray-cluster 镜像 ===")
out,err=run(tgt,"echo %s | sudo -S docker images --format '{{.Repository}}:{{.Tag}} {{.ID}}' | grep -i ray-cluster || echo 'RAY_IMAGE_GONE'" % PASS)
print("  "+(out or err or "RAY_IMAGE_GONE"))

# 4) 155 上是否有 ray-cluster 镜像可跨节点 save/load
print("\n=== 155 本地 ray-cluster 镜像 (候选恢复源) ===")
out,err=run(jump,"echo %s | sudo -S docker images --format '{{.Repository}}:{{.Tag}} {{.ID}}' | grep -i ray-cluster || echo 'NOT_ON_155'" % PASS)
print("  "+(out or err or "NOT_ON_155"))

# 5) alcor-local-registry 容器状态 (155, 看是否私有镜像仓库可用)
print("\n=== 155 alcor-local-registry 容器状态 ===")
out,_=run(jump,"echo %s | sudo -S docker ps -a --filter name=alcor-local-registry --format '{{.Names}} {{.Status}} {{.Ports}}'" % PASS)
print("  "+(out or "(无)"))

# 6) runc 路径与版本 (54)
print("\n=== 54 runc 详情 ===")
out,_=run(tgt,"echo %s | sudo -S which runc; echo %s | sudo -S runc --version | head -2" % (PASS,PASS))
print("  "+out.replace("\n","\n  "))

tgt.close(); jump.close()
print("\nDONE")

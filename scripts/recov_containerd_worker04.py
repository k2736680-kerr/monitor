#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""recov_containerd_worker04.py — 救助: 重启 containerd snapshotter 状态 + 重试 fresh run"""
import paramiko, time, urllib.request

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
    i,o,e=c.exec_command(cmd,timeout=90)
    return o.read().decode("utf-8","replace").strip(), e.read().decode("utf-8","replace").strip()

jump=ssh(JUMP); tgt=ssh(TARGET,via=jump)
print("跳板:",run(jump,"echo OK")[0].strip(),"| 目标:",run(tgt,"echo OK")[0].strip())

# 清掉半创建容器
run(tgt,"echo %s | sudo -S docker rm -f node-exporter worker-04 2>/dev/null || true"%PASS)

print("\n[1] 重启 containerd (snapshotter 状态重载)")
out,err=run(tgt,"echo %s | sudo -S systemctl restart containerd"%PASS)
print("  out:",out,"err:",err[:120])
print("  再重启 docker")
out,err=run(tgt,"echo %s | sudo -S systemctl restart docker"%PASS)
print("  out:",out,"err:",err[:120])

print("\n[2] 等 daemon 就绪")
for i in range(30):
    time.sleep(4)
    out,_=run(tgt,"echo %s | sudo -S docker info >/dev/null 2>&1 && echo READY || echo NO"%PASS)
    if "READY" in out:
        print("  ready (%.0fs)"%(i*4)); break
else:
    print("  !! daemon 未就绪, 中止"); raise SystemExit(1)

print("\n[3] fresh run node-exporter (本地健康镜像) 测试 runc 是否恢复")
out,err=run(tgt,"echo %s | sudo -S docker run -d --name node-exporter --restart unless-stopped --network host --pid host --security-opt label=disable --log-opt max-size=20m --log-opt max-file=3 -v /:/host:ro,rslave prom/node-exporter:v1.9.1 --path.rootfs=/host '--collector.filesystem.mount-points-exclude=^/(dev|proc|sys|run/credentials/.+|var/lib/docker/.+)($|/)' 2>&1"%PASS)
print("  out:",out[:240])
print("  err:",err[:240])
if "time" in (out+err) or "runc" in (out+err):
    print("\n  >>> runc time-namespace 故障依旧 -> 需宿主重启, 停止救助")
    run(tgt,"echo %s | sudo -S docker rm -f node-exporter 2>/dev/null || true"%PASS)
    tgt.close(); jump.close(); print("\nABORT"); raise SystemExit(2)

time.sleep(10)
print("\n[4] 验证")
print("  ps:",run(tgt,"echo %s | sudo -S docker ps -a --filter name=node-exporter --format '{{.Names}} {{.Status}}'"%PASS)[0])
p=run(tgt,"echo %s | sudo -S ss -tlnp 2>/dev/null | grep ':9100' || echo NO_LISTEN"%PASS)[0]
print("  9100:",p or "NO_LISTEN")
tgt.close()
print("\n[5] 155 up{worker-04,node}")
op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
try:
    u="http://%s:9090/api/v1/query?query=up{instance=\"worker-04\",job=\"node\"}"%JUMP
    d=json.loads(op.open(u,timeout=10).read().decode())
    r=d.get("data",{}).get("result",[])
    print("  up=", r[0]["value"][1] if r else "no_data")
except Exception as ex:
    print("  ERR",ex)
print("\nDONE_OK")

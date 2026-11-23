#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rebuild_worker04.py — 155 跳板双跳修复 worker-04 docker 存储损坏
参数 100% 来源: scripts/worker04_inspect/{node-exporter,worker-04}.json
动作(变更): docker rm -f node-exporter worker-04 -> docker run 重建
不碰: jenkins-agent / alcor-local-registry (与本报警无关)
验证: docker ps 状态 + 端口监听 + 155 Prometheus up + ray worker 数
"""
import paramiko, time, json, urllib.request, socket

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
    return o.read().decode("utf-8","replace"), e.read().decode("utf-8","replace")

# 重建脚本(写到目标 /tmp, 用单引号 heredoc 防止本机变量展开)
rebuild = r'''#!/bin/bash
set -e
echo '%s' | sudo -S docker rm -f node-exporter worker-04 2>/dev/null || true

# --- node-exporter ---
echo '%s' | sudo -S docker run -d --name node-exporter --restart unless-stopped \
  --network host --pid host --security-opt label=disable \
  --log-opt max-size=20m --log-opt max-file=3 \
  -v /:/host:ro,rslave \
  prom/node-exporter:v1.9.1 \
  --path.rootfs=/host '--collector.filesystem.mount-points-exclude=^/(dev|proc|sys|run/credentials/.+|var/lib/docker/.+)($|/)'

# --- ray worker-04 ---
echo '%s' | sudo -S docker run -d --name worker-04 --restart unless-stopped \
  --network host \
  --log-opt max-size=100m --log-opt max-file=5 \
  -v ray-worker-data:/ray:rw \
  ray-cluster:2.58.0-py311-cpu \
  ray start --address=10.0.30.155:6379 --node-ip-address=10.0.30.54 --node-manager-port=18080 --object-manager-port=18081 --metrics-export-port=18082 --dashboard-agent-listen-port=52365 --dashboard-agent-grpc-port=52366 --runtime-env-agent-port=52367 --min-worker-port=24000 --max-worker-port=24199 --num-cpus=10 --num-gpus=0 --resources='{"pi_agent":3}' --object-store-memory=3221225472 --temp-dir=/ray/tmp --object-spilling-directory=/ray/spill --disable-usage-stats --block
''' % (PASS, PASS, PASS)

jump=ssh(JUMP)
print("跳板登录:", run(jump,"echo OK")[0].strip())
tgt=ssh(TARGET,via=jump)

# 写脚本到目标
i,o,e=tgt.exec_command("cat > /tmp/rebuild_worker04.sh", timeout=30)
i.write(rebuild); i.close()
print("写脚本:", (o.read().decode()+e.read().decode()).strip() or "ok")

print("=== 执行重建 ===")
out,err=run(tgt, "echo %s | sudo -S bash /tmp/rebuild_worker04.sh" % PASS)
print(out.strip())
if err.strip():
    print("STDERR:", err.strip())

print("=== 清理临时脚本 ===")
run(tgt, "echo %s | sudo -S rm -f /tmp/rebuild_worker04.sh" % PASS)

time.sleep(12)
print("\n=== 容器状态 ===")
print(run(tgt, "echo %s | sudo -S docker ps -a --filter name=node-exporter --filter name=worker-04 --format 'table {{.Names}}\\t{{.Status}}'" % PASS)[0].strip())

print("\n=== 端口监听 (9100/18082) ===")
p=run(tgt, "echo %s | sudo -S ss -tlnp 2>/dev/null | grep -E ':9100|:18082' || echo NO_LISTEN" % PASS)[0].strip()
print(p or "NO_LISTEN")

tgt.close()

print("\n=== 155 Prometheus up{worker-04} ===")
op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
for job in ["node","ray","clickhouse"]:
    try:
        u="http://%s:9090/api/v1/query?query=up{instance=\"worker-04\",job=\"%s\"}"%(JUMP,job)
        d=json.loads(op.open(u,timeout=10).read().decode())
        r=d.get("data",{}).get("result",[])
        print("  job=%-11s up=%s"%(job, r[0]["value"][1] if r else "no_data"))
    except Exception as ex:
        print("  job=%-11s ERR %s"%(job,ex))

print("\n=== ray 集群 worker 数 (155 head) ===")
try:
    u="http://%s:8080/api/v0/cluster?filter_keys=*"%(JUMP)
    # 简单用 ray dashboard 的 nodes 接口
    u2="http://%s:8080/api/v0/nodes"%(JUMP)
    d=json.loads(op.open(u2,timeout=10).read().decode())
    ns=d.get("data",{}).get("nodes",[]) if isinstance(d.get("data"),dict) else []
    print("  nodes:", len(ns), [n.get("NodeID","?")[:8] for n in ns][:6])
except Exception as ex:
    print("  ray nodes probe ERR %s (非致命)"%ex)
print("\nDONE")

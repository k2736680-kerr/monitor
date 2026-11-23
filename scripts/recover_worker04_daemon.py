#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
recover_worker04_daemon.py — 重启 worker-04 docker 守护进程修复 overlay/runc 损坏
1) 清理半创建容器 (Created 态 node-exporter)
2) 重启 docker 守护进程 (仅 worker-04 本机, 不动 155)
3) 等 daemon ready
4) 尝试 docker start 原容器; 若仍 RWLayer nil 则 rm + run 重建
5) 验证端口 + 155 Prometheus up
"""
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
    return o.read().decode("utf-8","replace"), e.read().decode("utf-8","replace")

jump=ssh(JUMP); tgt=ssh(TARGET,via=jump)
print("跳板:", run(jump,"echo OK")[0].strip())
print("目标:", run(tgt,"echo OK")[0].strip())

# 0) 清理之前 Created 态的 node-exporter + 可能存在的 worker-04
print("\n[0] 清理半创建容器")
run(tgt, "echo %s | sudo -S docker rm -f node-exporter worker-04 2>/dev/null || true" % PASS)

# 1) 重启 docker 守护进程 (仅 54)
print("\n[1] 重启 docker 守护进程 (worker-04 本机)")
out,err=run(tgt, "echo %s | sudo -S systemctl restart docker" % PASS)
print("restart out:", out.strip(), "err:", err.strip())
# 兜底
if "command not found" in err or "Failed to" in err:
    print("  systemctl 失败, 试 service ...")
    run(tgt, "echo %s | sudo -S service docker restart" % PASS)

# 2) 等 daemon ready
print("\n[2] 等待 daemon 就绪 ...")
ready=False
for i in range(30):
    time.sleep(4)
    out,_=run(tgt, "echo %s | sudo -S docker info >/dev/null 2>&1 && echo READY || echo NOTREADY" % PASS)
    if "READY" in out:
        ready=True; print("  daemon ready (%.0fs)"%(i*4)); break
if not ready:
    print("  !! daemon 未在 120s 内就绪, 中止"); jump.close(); tgt.close(); raise SystemExit(1)

print("\n[3] docker ps -a (看原容器 RWLayer 是否恢复)")
print(run(tgt, "echo %s | sudo -S docker ps -a --format 'table {{.Names}}\\t{{.Status}}'" % PASS)[0].strip())

# 4) 尝试 start 原容器 (若 rm 过则不存在 -> 走重建)
def start_or_rebuild(name, run_cmd):
    out,err=run(tgt, "echo %s | sudo -S docker start %s 2>&1" % (PASS,name))
    if "RWLayer" in out or "No such container" in out or "does not exist" in out or "Error" in out:
        print(f"  {name} start 失败 ({out.strip()[:80]}), 重建 ...")
        run(tgt, "echo %s | sudo -S docker rm -f %s 2>/dev/null || true" % (PASS,name))
        out,err=run(tgt, run_cmd)
        print(f"  rebuild {name}:", out.strip()[:200], err.strip()[:200])
    else:
        print(f"  {name} start: {out.strip()}")

node_run=("echo %s | sudo -S docker run -d --name node-exporter --restart unless-stopped "
  "--network host --pid host --security-opt label=disable "
  "--log-opt max-size=20m --log-opt max-file=3 "
  "-v /:/host:ro,rslave prom/node-exporter:v1.9.1 "
  "--path.rootfs=/host '--collector.filesystem.mount-points-exclude=^/(dev|proc|sys|run/credentials/.+|var/lib/docker/.+)($|/)'" % PASS)

ray_run=("echo %s | sudo -S docker run -d --name worker-04 --restart unless-stopped "
  "--network host --log-opt max-size=100m --log-opt max-file=5 "
  "-v ray-worker-data:/ray:rw ray-cluster:2.58.0-py311-cpu "
  "ray start --address=10.0.30.155:6379 --node-ip-address=10.0.30.54 --node-manager-port=18080 "
  "--object-manager-port=18081 --metrics-export-port=18082 --dashboard-agent-listen-port=52365 "
  "--dashboard-agent-grpc-port=52366 --runtime-env-agent-port=52367 --min-worker-port=24000 "
  "--max-worker-port=24199 --num-cpus=10 --num-gpus=0 --resources='{\"pi_agent\":3}' "
  "--object-store-memory=3221225472 --temp-dir=/ray/tmp --object-spilling-directory=/ray/spill "
  "--disable-usage-stats --block" % PASS)

print("\n[4] 恢复 node-exporter / worker-04")
start_or_rebuild("node-exporter", node_run)
start_or_rebuild("worker-04", ray_run)

time.sleep(12)
print("\n[5] 容器状态")
print(run(tgt, "echo %s | sudo -S docker ps -a --filter name=node-exporter --filter name=worker-04 --format 'table {{.Names}}\\t{{.Status}}'" % PASS)[0].strip())
print("\n[6] 端口监听")
p=run(tgt, "echo %s | sudo -S ss -tlnp 2>/dev/null | grep -E ':9100|:18082' || echo NO_LISTEN" % PASS)[0].strip()
print(p or "NO_LISTEN")
tgt.close()

print("\n[7] 155 Prometheus up{worker-04}")
op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
for job in ["node","ray","clickhouse"]:
    try:
        u="http://%s:9090/api/v1/query?query=up{instance=\"worker-04\",job=\"%s\"}"%(JUMP,job)
        d=json.loads(op.open(u,timeout=10).read().decode())
        r=d.get("data",{}).get("result",[])
        print("  job=%-11s up=%s"%(job, r[0]["value"][1] if r else "no_data"))
    except Exception as ex:
        print("  job=%-11s ERR %s"%(job,ex))
print("\nDONE")

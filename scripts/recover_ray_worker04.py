#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
recover_ray_worker04.py — 155 save ray 镜像 -> 54 load -> 重建 worker-04 容器
1) 155 上 docker save ray-cluster:2.58.0-py311-cpu -> /tmp/ray-img.tar (本地文件, 不走网盘)
2) scp 155 -> 54 /tmp/ray-img.tar
3) 54 上 docker load
4) 54 上 docker run 重建 worker-04 (参数 1:1 来源 scripts/worker04_inspect/worker-04.json)
5) 验证 :18082 监听 + 155 Prometheus up{worker-04,ray}
"""
import paramiko, time, urllib.request

JUMP="10.0.30.155"; TARGET="10.0.30.54"; USER="hadoop"; PASS="hdfs@100.com"
IMG="ray-cluster:2.58.0-py311-cpu"; TAR="/tmp/ray-img.tar"

def ssh(host):
    c=paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(host,username=USER,password=PASS,timeout=20); return c

def run(c,cmd):
    i,o,e=c.exec_command(cmd,timeout=120)
    return o.read().decode("utf-8","replace").strip(), e.read().decode("utf-8","replace").strip()

jump=ssh(JUMP)
print("[1] 155 上 docker save 镜像 (本地文件)")
out,err=run(jump,"echo %s | sudo -S docker save %s -o %s && ls -lh %s"%(PASS,IMG,TAR,TAR))
print("  ",out.replace("\n","\n   ") or err)

print("[2] scp 155 -> 54 (用 paramiko 经跳板不存在, 走 ssh 通道)")
# 在 155 上直接 scp 到 54 (同网段)
out,err=run(jump,"echo %s | sudo -S scp -o StrictHostKeyChecking=no %s %s@%s:%s 2>&1"%(PASS,TAR,USER,TARGET,TAR))
print("  scp out:",out[:200] or "(ok)","err:",err[:200])
# 校验 54 收到
tgt=paramiko.SSHClient(); tgt.set_missing_host_key_policy(paramiko.AutoAddPolicy())
t=jump.get_transport(); ch=t.open_channel("direct-tcpip",(TARGET,22),(JUMP,22))
tgt.connect(TARGET,username=USER,password=PASS,sock=ch,timeout=20)
o,_=run(tgt,"echo %s | sudo -S ls -lh %s"%(PASS,TAR))
print("  54 收到:",o)

print("[3] 54 上 docker load")
out,err=run(tgt,"echo %s | sudo -S docker load -i %s 2>&1"%(PASS,TAR))
print("  load:",out[:200] or err[:200])
o,_=run(tgt,"echo %s | sudo -S docker images --format '{{.Repository}}:{{.Tag}} {{.ID}}' | grep ray-cluster"%PASS)
print("  镜像:",o)

print("[4] 重建 worker-04 容器 (参数 1:1 还原)")
run(tgt,"echo %s | sudo -S docker rm -f worker-04 2>/dev/null || true"%PASS)
ray_cmd=("echo %s | sudo -S docker run -d --name worker-04 --restart unless-stopped "
  "--network host --log-opt max-size=100m --log-opt max-file=5 "
  "-v ray-worker-data:/ray:rw %s "
  "ray start --address=10.0.30.155:6379 --node-ip-address=10.0.30.54 --node-manager-port=18080 "
  "--object-manager-port=18081 --metrics-export-port=18082 --dashboard-agent-listen-port=52365 "
  "--dashboard-agent-grpc-port=52366 --runtime-env-agent-port=52367 --min-worker-port=24000 "
  "--max-worker-port=24199 --num-cpus=10 --num-gpus=0 --resources='{\"pi_agent\":3}' "
  "--object-store-memory=3221225472 --temp-dir=/ray/tmp --object-spilling-directory=/ray/spill "
  "--disable-usage-stats --block"%(PASS,IMG))
out,err=run(tgt,ray_cmd)
print("  run out:",out[:160] or "(空)","| err:",err[:200])
time.sleep(15)

print("[5] 验证")
print("  ps:",run(tgt,"echo %s | sudo -S docker ps -a --filter name=worker-04 --format '{{.Names}} {{.Status}}'"%PASS)[0])
p=run(tgt,"echo %s | sudo -S ss -tlnp 2>/dev/null | grep ':18082' || echo NO_LISTEN"%PASS)[0]
print("  18082:",p or "NO_LISTEN")
# 清 tmp
run(tgt,"echo %s | sudo -S rm -f %s"%(PASS,TAR))
run(jump,"echo %s | sudo -S rm -f %s"%(PASS,TAR))
tgt.close(); jump.close()

print("\n[6] 155 Prometheus up{worker-04}")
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

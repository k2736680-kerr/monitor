#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
stream_ray_img_54.py — 流式把 155 的 ray 镜像传送到 54 (不经 sshpass/不落盘)
1) 155: echo pass | sudo -S docker save IMG  -> stdout 流
2) 脚本边读边经跳板通道写给 54: cat > /tmp/ray-img.tar
3) 校验镜像 ID 一致
4) 54: docker load
5) 54: 重建 worker-04 (参数 1:1 还原)
6) 验证 :18082 + 155 Prometheus up
"""
import paramiko, time, urllib.request, hashlib

JUMP="10.0.30.155"; TARGET="10.0.30.54"; USER="hadoop"; PASS="hdfs@100.com"
IMG="ray-cluster:2.58.0-py311-cpu"; TAR="/tmp/ray-img.tar"

def connect(host, via=None, sock=None):
    c=paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    if via:
        t=via.get_transport(); ch=t.open_channel("direct-tcpip",(host,22),(JUMP,22))
        c.connect(TARGET,username=USER,password=PASS,sock=ch,timeout=60)
    elif sock:
        c.connect(host,username=USER,password=PASS,sock=sock,timeout=60)
    else:
        c.connect(host,username=USER,password=PASS,timeout=60)
    return c

def run(c,cmd,timeout=120):
    i,o,e=c.exec_command(cmd,timeout=timeout)
    return o.read().decode("utf-8","replace").strip(), e.read().decode("utf-8","replace").strip()

jump=connect(JUMP)
print("[1] 155 镜像 ID")
o155id,_=run(jump,"echo %s | sudo -S docker images --format '{{.ID}}' %s"%(PASS,IMG))
print("  155 %s ->"%IMG, o155id)

print("[2] 155 docker save 流式 -> 54 cat (管道)")
# 155 端 save 进程
i_s,o_s,e_s=jump.exec_command("echo %s | sudo -S docker save %s"%(PASS,IMG),timeout=900)
# 54 端连接
t=jump.get_transport(); chan=t.open_channel("direct-tcpip",(TARGET,22),(JUMP,22))
tgt=connect(TARGET,sock=chan)
i_w,o_w,e_w=tgt.exec_command("cat > %s"%TAR,timeout=900)
bufsize=1024*1024; total=0; last=time.time()
while True:
    chunk=o_s.read(bufsize)
    if not chunk: break
    i_w.write(chunk); total+=len(chunk)
    if time.time()-last>20:
        print("  ... 已流 %d MB"%(total//1024//1024)); last=time.time()
i_w.close()
print("  流完成, 共 %d MB"%(total//1024//1024))
err_s=e_s.read().strip(); 
if err_s: print("  save stderr:",err_s[:200])

print("[3] 校验 54 镜像 ID")
o54chk,_=run(tgt,"echo %s | sudo -S ls -lh %s && echo %s | sudo -S docker load -i %s 2>&1"%(PASS,TAR,PASS,TAR))
print("  ",o54chk.replace("\n","\n   ")[:400])
o54id,_=run(tgt,"echo %s | sudo -S docker images --format '{{.ID}}' %s"%(PASS,IMG))
print("  54 %s ->"%IMG, o54id)
print("  一致:", "YES" if o54id.strip()==o155id.strip() else "NO (需检查)")

print("[4] 重建 worker-04 容器")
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
out,err=run(tgt,ray_cmd,timeout=120)
print("  run:",out[:80] or "(空)","| err:",err[:200])
time.sleep(15)

print("[5] 验证")
print("  ps:",run(tgt,"echo %s | sudo -S docker ps -a --filter name=worker-04 --format '{{.Names}} {{.Status}}'"%PASS)[0])
p=run(tgt,"echo %s | sudo -S ss -tlnp 2>/dev/null | grep ':18082' || echo NO_LISTEN"%PASS)[0]
print("  18082:",p or "NO_LISTEN")
run(tgt,"echo %s | sudo -S rm -f %s"%(PASS,TAR))  # 清 54 临时 tar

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

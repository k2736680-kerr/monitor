#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fix_time_ns_worker04.py — 修复 worker-04 docker time-namespace 故障 (可逆配置改动)
1) 备份 /etc/docker/daemon.json -> .bak.20261103
2) 写入合并后 daemon.json (新增 features.time-namespaces=false)
3) 校验 JSON 合法
4) 重启 docker
5) fresh run node-exporter 验证 runc 是否恢复
"""
import paramiko, time, json

JUMP="10.0.30.155"; TARGET="10.0.30.54"; USER="hadoop"; PASS="hdfs@100.com"

# 合并后的 daemon.json (原内容 + features.time-namespaces:false)
NEW_JSON = r'''{
  "log-driver": "json-file",
  "log-opts": {"max-size": "100m", "max-file": "5"},
  "userland-proxy": false,
  "features": {"time-namespaces": false},
  "proxies": {
    "http-proxy": "http://10.0.30.155:17887",
    "https-proxy": "http://10.0.30.155:17887",
    "no-proxy": "localhost,127.0.0.1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"
  }
}'''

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

# 0) 备份
print("\n[0] 备份原 daemon.json")
out,err=run(tgt,"echo %s | sudo -S cp /etc/docker/daemon.json /etc/docker/daemon.json.bak.20261103 && echo BACKED_UP"%PASS)
print("  ",out or err)

# 1) 写新配置到 /tmp 并校验 JSON
print("\n[1] 写新 daemon.json (/tmp/daemon.new.json) 并校验")
i,o,e=tgt.exec_command("cat > /tmp/daemon.new.json", timeout=30)
i.write(NEW_JSON+"\n"); i.close()
o,err=run(tgt,"python3 -m json.tool /tmp/daemon.new.json >/dev/null 2>&1 && echo VALID_JSON || echo INVALID_JSON")
print("  ",o or err)
if "INVALID" in o:
    print("  !! JSON 非法, 中止"); raise SystemExit(1)

# 2) 落盘
print("\n[2] 覆盖 /etc/docker/daemon.json")
out,err=run(tgt,"echo %s | sudo -S cp /tmp/daemon.new.json /etc/docker/daemon.json && echo COPIED"%PASS)
print("  ",out or err)

# 3) 重启 docker
print("\n[3] 重启 docker (让 features 生效)")
out,err=run(tgt,"echo %s | sudo -S systemctl restart docker"%PASS)
print("  out:",out,"err:",err[:120])

for i in range(30):
    time.sleep(4)
    out,_=run(tgt,"echo %s | sudo -S docker info >/dev/null 2>&1 && echo READY || echo NO"%PASS)
    if "READY" in out:
        print("  daemon ready (%.0fs)"%(i*4)); break
else:
    print("  !! daemon 未就绪, 中止"); raise SystemExit(1)

# 4) fresh run 验证
print("\n[4] fresh run node-exporter (本地健康镜像) 验证 runc")
run(tgt,"echo %s | sudo -S docker rm -f node-exporter 2>/dev/null || true"%PASS)
out,err=run(tgt,("echo %s | sudo -S docker run -d --name node-exporter --restart unless-stopped "
  "--network host --pid host --security-opt label=disable --log-opt max-size=20m --log-opt max-file=3 "
  "-v /:/host:ro,rslave prom/node-exporter:v1.9.1 --path.rootfs=/host "
  "'--collector.filesystem.mount-points-exclude=^/(dev|proc|sys|run/credentials/.+|var/lib/docker/.+)($|/)' 2>&1"%PASS))
print("  out:",out[:200])
if "time" in (out+err) or "runc" in (out+err):
    print("  >>> 仍报 time-namespace 故障 -> 需宿主重启")
    run(tgt,"echo %s | sudo -S docker rm -f node-exporter 2>/dev/null || true"%PASS)
    jump.close(); tgt.close(); raise SystemExit(2)

time.sleep(10)
print("\n[5] 验证")
print("  ps:",run(tgt,"echo %s | sudo -S docker ps -a --filter name=node-exporter --format '{{.Names}} {{.Status}}'"%PASS)[0])
p=run(tgt,"echo %s | sudo -S ss -tlnp 2>/dev/null | grep ':9100' || echo NO_LISTEN"%PASS)[0]
print("  9100:",p or "NO_LISTEN")
print("\n  >>> runc 已恢复, daemon.json 修复生效 (后续再处理 ray 镜像与 worker-04)")
tgt.close(); jump.close()
print("\nDONE_FIX_OK")

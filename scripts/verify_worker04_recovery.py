#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_worker04_recovery.py — 最终验证 worker-04 三指标恢复 + ray 集群 worker 数 + 报警状态"""
import json, urllib.request, paramiko

JUMP="10.0.30.155"; TARGET="10.0.30.54"; USER="hadoop"; PASS="hdfs@100.com"

def q(url):
    try:
        r=urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url,timeout=10)
        return json.loads(r.read().decode())
    except Exception as e:
        return {"_err":str(e)}

print("=== 155 Prometheus up{worker-04} ===")
for job in ["node","ray","clickhouse"]:
    d=q("http://%s:9090/api/v1/query?query=up{instance=\"worker-04\",job=\"%s\"}"%(JUMP,job))
    r=d.get("data",{}).get("result",[])
    print("  job=%-11s up=%s"%(job, r[0]["value"][1] if r else "no_data"))

print("\n=== Alertmanager 是否还有 worker-04 相关 firing ===")
d=q("http://%s:9093/api/v2/alerts"%JUMP)
if "_err" in d:
    print("  (9093 不可直连或需认证:",d["_err"],") 改查 prometheus alerts")
    d=q("http://%s:9090/api/v1/alerts"%JUMP)
    if "_err" in d:
        print("  prometheus alerts 也查不到:",d["_err"]); alerts=[]
    else:
        alerts=d.get("data",{}).get("alerts",[])
else:
    alerts=d.get("data",[])
firing=[a for a in alerts if a.get("status",{}).get("state")=="active" and "worker-04" in str(a.get("labels",{}).get("instance",""))+str(a)]
print("  worker-04 相关 firing 数:",len(firing))
for a in firing:
    print("   -",a.get("labels",{}).get("alertname"),"|",a.get("annotations",{}).get("summary",""))

print("\n=== ray 集群节点数 (155 head dashboard) ===")
d=q("http://%s:8080/api/v0/nodes"%JUMP)
if "_err" in d:
    print("  ray dashboard 8080 不可直连:",d["_err"])
else:
    ns=d.get("data",{}).get("nodes",[]) if isinstance(d.get("data"),dict) else []
    print("  nodes:",len(ns))
    for n in ns[:8]:
        print("   -",n.get("NodeID","?")[:12], n.get("NodeManagerAddress"), n.get("State"))

# 跳板双跳确认 54 上两容器真实状态 + 端口
c=paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(JUMP,username=USER,password=PASS,timeout=20)
t=c.get_transport(); ch=t.open_channel("direct-tcpip",(TARGET,22),(JUMP,22))
tgt=paramiko.SSHClient(); tgt.set_missing_host_key_policy(paramiko.AutoAddPolicy())
tgt.connect(TARGET,username=USER,password=PASS,sock=ch,timeout=20)
i,o,e=tgt.exec_command("echo %s | sudo -S docker ps --format 'table {{.Names}}\\t{{.Status}}' && echo '---ports---' && (echo %s | sudo -S ss -tlnp 2>/dev/null | grep -E ':9100|:18082')"%(PASS,PASS),timeout=40)
print("\n=== 54 容器状态(最终) ===")
print(o.read().decode().strip())
print(e.read().decode().strip()[:200])
tgt.close(); c.close()
print("\nDONE")

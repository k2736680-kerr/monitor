"""
独立只读核验：worker-02(52)/04(54) 的 runc 是否已换成 1.3.4（与 01/05 同 sha256）。
不动任何东西。
"""
import paramiko, json, urllib.request

BASTION="10.0.30.155"; USER="hadoop"; PASS="hdfs@100.com"
def ipmap():
    o=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    d=json.loads(o.open("http://%s:9090/api/v1/targets"%BASTION,timeout=10).read().decode())
    m={}
    for t in d["data"]["activeTargets"]:
        i=t.get("labels",{}).get("instance","")
        if i.startswith("worker-"): m[i]=t.get("scrapeUrl","").split("//",1)[-1].split(":")[0]
    return m
def conn(h,sock=None):
    c=paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(h,22,USER,PASS,timeout=25,allow_agent=False,look_for_keys=False,sock=sock); return c
def run(c,cmd,t=40):
    i,o,e=c.exec_command(cmd,timeout=t); return o.read().decode('utf-8','replace').strip() or e.read().decode('utf-8','replace').strip()
m=ipmap(); b=conn(BASTION); bt=b.get_transport()
for n in ["worker-02","worker-04"]:
    ip=m[n]; ch=bt.open_channel("direct-tcpip",(ip,22),("",0)); c=conn(ip,sock=ch)
    ver=run(c,"echo '%s' | sudo -S -p '' /usr/bin/runc --version 2>/dev/null | head -1"%PASS)
    sha=run(c,"echo '%s' | sudo -S -p '' sha256sum /usr/bin/runc"%PASS)
    print("%s (%s): %s | %s"%(n,ip,ver,sha))
    c.close()
b.close()

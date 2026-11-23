# -*- coding: utf-8 -*-
"""重启 Grafana 清掉头像内存缓存，再核对两人的图已经是 JPEG。"""
import hashlib
import base64
import time
import urllib.request
import urllib.error

import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=20)
i, o, e = c.exec_command("docker restart grafana", timeout=120)
print(o.read().decode().strip(), e.read().decode().strip())
c.close()

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
token = base64.b64encode(b"admin:34125789").decode()
for i in range(20):
    try:
        with opener.open("http://10.0.30.155:3002/api/health", timeout=5) as r:
            print("health", r.status)
            break
    except Exception as ex:
        print("wait", i, type(ex).__name__)
        time.sleep(3)

for email in ("kerr@moyoung.com", "ads@moyoung.com"):
    h = hashlib.sha256(email.encode()).hexdigest()
    req = urllib.request.Request(
        "http://10.0.30.155:3002/avatar/" + h,
        headers={"Authorization": "Basic " + token},
    )
    with opener.open(req, timeout=20) as r:
        body = r.read()
        print(email, r.headers.get("Content-Type"), len(body), body[:4])
        open(r"D:\AutoTestTools\Projects\监控\avatar-%s.jpg" % email.split("@")[0], "wb").write(body)

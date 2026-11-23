# -*- coding: utf-8 -*-
import json
import urllib.request
import base64

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
with opener.open("http://10.0.30.155:3002/login", timeout=20) as r:
    html = r.read().decode("utf-8", "replace")
print("login", r.status, "hide-ding-id", "hide-ding-id" in html, "isDingId", "isDingId" in html)

token = base64.b64encode(b"admin:34125789").decode()
req = urllib.request.Request("http://10.0.30.155:3002/api/users?perpage=50", headers={"Authorization": "Basic " + token})
with opener.open(req, timeout=20) as r:
    users = json.loads(r.read().decode())
for u in users:
    labels = ",".join(u.get("authLabels") or [])
    if "OAuth" in labels or "Generic" in labels or u.get("id") in (10, 11):
        print(u.get("id"), u.get("name"), u.get("login"), labels)

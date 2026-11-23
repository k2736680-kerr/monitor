# -*- coding: utf-8 -*-
"""用接收器资源本体作为 body 调用新 test 接口"""
import json
import urllib.request
import base64

GRAFANA = "http://10.0.30.155:3002"
AUTH = base64.b64encode(b"admin:34125789").decode()
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
API = "/apis/notifications.alerting.grafana.app/v1beta1/namespaces/default"


def req(method, path, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    r = urllib.request.Request(GRAFANA + path, data=data, method=method,
                               headers={"Authorization": "Basic " + AUTH,
                                        "Content-Type": "application/json"})
    try:
        with opener.open(r, timeout=90) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return resp.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8", "replace") or "{}")


st, lst = req("GET", API + "/receivers")
target = None
for it in lst.get("items", []):
    if "魔样生产告警" in json.dumps(it, ensure_ascii=False):
        target = it
        break
name = target["metadata"]["name"]
print("receiver:", name)

# 尝试1：完整 receiver 资源作为 body
st, resp = req("POST", "%s/receivers/%s/test" % (API, name), target)
print("try full receiver body ->", st)
print(json.dumps(resp, ensure_ascii=False)[:800])

# 尝试2：receiver + test alert 定义
body2 = json.loads(json.dumps(target))
body2["testAlert"] = {
    "annotations": {
        "summary": "【测试】数据库告警路由与钉钉投递验证，可忽略",
        "description": "人工触发的接触点测试（10-29 数据库告警核查）。",
    },
    "labels": {
        "alertname": "测试-生产告警群路由验证",
        "cluster": "moyoung-prod",
        "instance": "test-route-1029",
        "node": "10.0.10.3",
        "severity": "critical",
    },
}
if st not in (200, 201, 202):
    st, resp = req("POST", "%s/receivers/%s/test" % (API, name), body2)
    print("try receiver+testAlert ->", st)
    print(json.dumps(resp, ensure_ascii=False)[:800])

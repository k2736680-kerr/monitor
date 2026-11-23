# -*- coding: utf-8 -*-
"""Grafana 13.2 新 API：列出接收器并对「魔样生产告警」执行测试投递"""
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
print("receivers status:", st)
for it in lst.get("items", []):
    print("  name=%s spec.title=%s | spec.integrations=%s" % (
        it["metadata"]["name"],
        (it.get("spec", {}).get("title") or "")[:40],
        [i.get("type") for i in it.get("spec", {}).get("integrations", [])]))

# 找魔样生产告警（按 spec.title 或按 uid 注解）
target = None
for it in lst.get("items", []):
    if "魔样生产告警" in json.dumps(it, ensure_ascii=False):
        target = it
        break
if not target:
    raise SystemExit("未找到魔样生产告警 receiver")

name = target["metadata"]["name"]
print("\ntarget metadata.name =", name)
print("target full spec keys:", list(target.get("spec", {}).keys()))

# 测试投递
test_body = {
    "alert": {
        "annotations": {
            "summary": "【测试】数据库告警路由与钉钉投递验证，可忽略",
            "description": "人工触发的接触点测试（10-29 数据库告警核查），验证「魔样生产告警」钉钉机器人可用性。"
        },
        "labels": {
            "alertname": "测试-生产告警群路由验证",
            "cluster": "moyoung-prod",
            "instance": "test-route-1029",
            "node": "10.0.10.3",
            "severity": "critical",
        },
    }
}
for ident in (name, "moyoung-prod-dingding"):
    st, resp = req("POST", "%s/receivers/%s/test" % (API, ident), test_body)
    print("\nPOST /receivers/%s/test -> %s" % (ident, st))
    print(json.dumps(resp, ensure_ascii=False, indent=1)[:1500])
    if st in (200, 201, 202):
        break

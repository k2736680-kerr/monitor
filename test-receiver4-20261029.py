# -*- coding: utf-8 -*-
"""尝试多种 body 形态调用新 test 端点"""
import json
import urllib.request
import base64

GRAFANA = "http://10.0.30.155:3002"
AUTH = base64.b64encode(b"admin:34125789").decode()
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
API = "/apis/notifications.alerting.grafana.app/v1beta1/namespaces/default"

TITLE = '云监控｜{{ if eq .Status "firing" }}告警{{ else }}恢复{{ end }}｜{{ .CommonLabels.alertname }}'
MSG = '{{ template "moyoung.cluster.message" . }}'
ALERT = {
    "annotations": {
        "summary": "【测试】数据库告警路由与钉钉投递验证，可忽略",
        "description": "人工触发的接触点测试（10-29 数据库告警核查），验证「魔样生产告警」钉钉机器人可用性。",
    },
    "labels": {
        "alertname": "测试-生产告警群路由验证",
        "cluster": "moyoung-prod",
        "instance": "test-route-1029",
        "node": "10.0.10.3",
        "severity": "critical",
    },
}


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
name = next(it["metadata"]["name"] for it in lst["items"]
            if "魔样生产告警" in json.dumps(it, ensure_ascii=False))

am_receiver = {
    "name": "魔样生产告警",
    "grafana_managed_receivers": [{
        "uid": "moyoung-prod-dingding",
        "name": "魔样生产告警",
        "type": "dingding",
        "disableResolveMessage": False,
        "settings": {"message": MSG, "msgType": "actionCard", "title": TITLE},
    }],
}

candidates = [
    ("am-format", {"receivers": [am_receiver], "alert": ALERT}),
    ("am-format-recv-key", {"receiver": am_receiver, "alert": ALERT}),
    ("bare-list", [am_receiver]),
]

for label, body in candidates:
    st, resp = req("POST", "%s/receivers/%s/test" % (API, name), body)
    print("try %-18s -> %s %s" % (label, st, json.dumps(resp, ensure_ascii=False)[:300]))
    if st in (200, 201, 202):
        break

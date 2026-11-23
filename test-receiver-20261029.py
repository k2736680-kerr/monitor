# -*- coding: utf-8 -*-
"""调用 Grafana 接触点测试接口（等价于 UI 的 Test 按钮）验证钉钉投递"""
import json
import urllib.request
import base64

GRAFANA = "http://10.0.30.155:3002"
AUTH = base64.b64encode(b"admin:34125789").decode()
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def post(path, body):
    req = urllib.request.Request(GRAFANA + path, data=json.dumps(body).encode("utf-8"),
                                 method="POST",
                                 headers={"Authorization": "Basic " + AUTH,
                                          "Content-Type": "application/json"})
    try:
        with opener.open(req, timeout=60) as r:
            return r.status, r.read().decode("utf-8", "replace")[:1000]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:1000]


TITLE = '云监控｜{{ if eq .Status "firing" }}告警{{ else }}恢复{{ end }}｜{{ .CommonLabels.alertname }}'
MSG = '{{ template "moyoung.cluster.message" . }}'

body = {
    "receivers": [{
        "name": "魔样生产告警",
        "grafana_managed_receivers": [{
            "uid": "moyoung-prod-dingding",
            "name": "魔样生产告警",
            "type": "dingding",
            "disableResolveMessage": False,
            "settings": {"message": MSG, "msgType": "actionCard", "title": TITLE},
        }],
    }],
    "alert": {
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
    },
}

print("=== 测试魔样生产告警（不带 secureSettings，期望后端用库中存的 webhook） ===")
st, txt = post("/api/alertmanager/grafana/config/api/v1/receivers/test", body)
print("status:", st)
print("resp:", txt)

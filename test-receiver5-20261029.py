# -*- coding: utf-8 -*-
"""尝试多种 body 形态调用新 test 端点（uid 版）"""
import json
import urllib.request
import urllib.error
import base64

GRAFANA = "http://10.0.30.155:3002"
AUTH = base64.b64encode(b"admin:34125789").decode()
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

TITLE = '云监控｜{{ if eq .Status "firing" }}告警{{ else }}恢复{{ end }}｜{{ .CommonLabels.alertname }}'
MSG = '{{ template "moyoung.cluster.message" . }}'

AM = {
    "name": "魔样生产告警",
    "grafana_managed_receivers": [{
        "uid": "moyoung-prod-dingding",
        "name": "魔样生产告警",
        "type": "dingding",
        "disableResolveMessage": False,
        "settings": {"message": MSG, "msgType": "actionCard", "title": TITLE},
    }],
}
ALERT = {
    "annotations": {"summary": "【测试】可忽略"},
    "labels": {"alertname": "测试-路由验证", "cluster": "moyoung-prod",
               "instance": "t", "severity": "critical"},
}


def post(path, body):
    req = urllib.request.Request(GRAFANA + path, data=json.dumps(body).encode("utf-8"),
                                 method="POST",
                                 headers={"Authorization": "Basic " + AUTH,
                                          "Content-Type": "application/json"})
    try:
        with opener.open(req, timeout=60) as r:
            return r.status, r.read().decode("utf-8", "replace")[:400]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:400]


URL = "/apis/notifications.alerting.grafana.app/v1beta1/namespaces/default/receivers/moyoung-prod-dingding/test"
print("1 am_bare      :", post(URL, AM))
print("2 am_plus_alert:", post(URL, dict(AM, alert=ALERT)))
print("3 am_wrapped   :", post(URL, {"receivers": [AM], "alert": ALERT}))

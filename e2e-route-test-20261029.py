# -*- coding: utf-8 -*-
"""
端到端验证「数据库告警 → 生产告警群 → 钉钉」链路：
1) 创建临时测试规则（恒真表达式，cluster=moyoung-prod，receiver=魔样生产告警）
2) 等待评估 + group_wait 投递
3) 检查：规则 firing 状态、AM receivers 的 lastNotifyAttempt、Grafana 日志中的钉钉错误
4) 删除临时规则（触发恢复通知，顺带验证 resolve 链路）
"""
import json
import time
import datetime
import urllib.request
import urllib.error
import base64

import paramiko

GRAFANA = "http://10.0.30.155:3002"
AUTH = base64.b64encode(b"admin:34125789").decode()
HDRS = {"Authorization": "Basic " + AUTH, "Content-Type": "application/json"}
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
UID = "test-prod-dingtalk-route-1029"


def api(method, path, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    r = urllib.request.Request(GRAFANA + path, data=data, headers=HDRS, method=method)
    try:
        with opener.open(r, timeout=60) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return resp.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8", "replace"))
        except Exception:
            return e.code, {}


# ---------- 1) 创建临时规则（照抄 prod-mysql-down 的结构） ----------
rule = {
    "uid": UID,
    "orgID": 1,
    "folderUID": "ffwlugepjxl34d",
    "ruleGroup": "Warehouse Infrastructure",
    "title": "【测试】钉钉生产群链路验证-1029",
    "condition": "C",
    "data": [
        {
            "refId": "A", "queryType": "", "relativeTimeRange": {"from": 600, "to": 0},
            "datasourceUid": "ray-prometheus",
            "model": {
                "datasource": {"type": "prometheus", "uid": "ray-prometheus"},
                "editorMode": "code",
                "expr": 'label_replace(label_replace(vector(1), "instance", "route-test-1029", "", ""), "node", "10.0.10.3", "", "")',
                "instant": True, "intervalMs": 1000, "legendFormat": "__auto",
                "maxDataPoints": 43200, "range": False, "refId": "A",
            },
        },
        {
            "refId": "B", "queryType": "", "relativeTimeRange": {"from": 0, "to": 0},
            "datasourceUid": "__expr__",
            "model": {
                "datasource": {"type": "__expr__", "uid": "__expr__"},
                "expression": "A", "intervalMs": 1000, "maxDataPoints": 43200,
                "reducer": "last", "refId": "B", "settings": {"mode": ""}, "type": "reduce",
            },
        },
        {
            "refId": "C", "queryType": "", "relativeTimeRange": {"from": 0, "to": 0},
            "datasourceUid": "__expr__",
            "model": {
                "conditions": [{
                    "evaluator": {"params": [0], "type": "gt"},
                    "operator": {"type": "and"},
                    "query": {"params": ["C"]},
                    "reducer": {"params": [], "type": "last"},
                    "type": "query",
                }],
                "datasource": {"type": "__expr__", "uid": "__expr__"},
                "expression": "B", "intervalMs": 1000, "maxDataPoints": 43200,
                "refId": "C", "type": "threshold",
            },
        },
    ],
    "noDataState": "OK",
    "execErrState": "Error",
    "for": "0s",
    "annotations": {
        "summary": "【测试】验证数据库告警→生产告警群→钉钉全链路（10-29 核查，可忽略）",
        "description": "人工创建的临时测试规则，验证『魔样生产告警』钉钉机器人登录/关键词/权限是否正常。稍后自动删除。",
    },
    "labels": {"cluster": "moyoung-prod", "severity": "critical", "test": "route-1029"},
    "isPaused": False,
    "notification_settings": {
        "receiver": "魔样生产告警",
        "group_by": ["grafana_folder", "alertname", "instance"],
        "group_wait": "30s", "group_interval": "5m", "repeat_interval": "4h",
    },
}

# 若上次残留则先删
api("DELETE", "/api/v1/provisioning/alert-rules/" + UID)
st, resp = api("POST", "/api/v1/provisioning/alert-rules", rule)
print("[create] POST ->", st, json.dumps(resp, ensure_ascii=False)[:200])
if st not in (200, 201):
    raise SystemExit(1)

# ---------- 2) 轮询等待 firing ----------
fired = False
for i in range(10):
    time.sleep(20)
    st, state = api("GET", "/api/prometheus/grafana/api/v1/rules")
    for g in state["data"]["groups"]:
        for r in g.get("rules", []):
            if r.get("name") == rule["title"]:
                print("[poll %d] state=%s health=%s alerts=%d" % (
                    i + 1, r.get("state"), r.get("health"), len(r.get("alerts", []))))
                if r.get("state") == "firing":
                    fired = True
    if fired:
        break
print("fired:", fired)

# ---------- 3) 等投递（group_wait 30s）后查证据 ----------
print("waiting 50s for group_wait + delivery ...")
time.sleep(50)

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=15)


def run(cmd, timeout=90):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode("utf-8", "replace"), e.read().decode("utf-8", "replace")


out, _ = run("docker logs grafana --since 8m 2>&1 | grep -iE 'dingding|dingtalk|errcode|notify|notification' | tail -40")
print("\n=== Grafana 日志（近 8 分钟，通知相关） ===")
print(out.strip() or "(无)")

st, rec = api("GET", "/api/alertmanager/grafana/config/api/v1/receivers")
print("\n=== AM receivers 投递状态 ===")
for rcv in rec:
    for integ in rcv.get("integrations", []):
        if rcv.get("name") == "魔样生产告警":
            print(json.dumps({"receiver": rcv.get("name"), **integ}, ensure_ascii=False))

# ---------- 4) 删除临时规则 ----------
st, resp = api("DELETE", "/api/v1/provisioning/alert-rules/" + UID)
print("\n[delete] DELETE ->", st, json.dumps(resp, ensure_ascii=False)[:120])
time.sleep(40)
out, _ = run("docker logs grafana --since 2m 2>&1 | grep -iE 'dingding|dingtalk|errcode|notify|notification' | tail -20")
print("--- 删除后日志（应含 resolved 投递，同样无 errcode 即为成功） ---")
print(out.strip() or "(无)")

st, state = api("GET", "/api/prometheus/grafana/api/v1/rules")
left = [r.get("name") for g in state["data"]["groups"] for r in g.get("rules", [])
        if "测试" in r.get("name", "")]
print("\n剩余测试规则（应为空）:", left)
print("总规则数:", sum(len(g.get("rules", [])) for g in state["data"]["groups"]))
c.close()
print("done.")

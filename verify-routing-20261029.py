# -*- coding: utf-8 -*-
"""
验证数据库告警 → 生产告警群 的完整链路：
A) 两条 DB 规则的 receiver 与 cluster 标签
B) Grafana 日志中近 96h 的钉钉投递错误
C) 发一条【测试】告警（cluster=moyoung-prod），走策略路由到「魔样生产告警」→ 钉钉
D) 等待投递后查日志结果，再发 resolved 结束测试
"""
import json
import time
import datetime
import urllib.request
import base64

import paramiko

GRAFANA = "http://10.0.30.155:3002"
AUTH = base64.b64encode(b"admin:34125789").decode()
HDRS = {"Authorization": "Basic " + AUTH, "Content-Type": "application/json"}
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def api(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(GRAFANA + path, data=data, headers=HDRS, method=method)
    with opener.open(r, timeout=30) as resp:
        raw = resp.read().decode("utf-8", "replace")
        return resp.status, (json.loads(raw) if raw.strip() else {})


# ---------- A) 两条数据库规则的 receiver / 标签 ----------
print("=== A) 数据库告警规则的路由配置 ===")
st, rules = api("GET", "/api/v1/provisioning/alert-rules")
for r in rules:
    if r["uid"] in ("prod-mysql-down", "prod-postgres-down"):
        ns = r.get("notification_settings") or {}
        print("[%s] %s" % (r["uid"], r["title"]))
        print("   labels:", json.dumps(r.get("labels"), ensure_ascii=False))
        print("   receiver(规则级直指):", ns.get("receiver"))
        print("   expr:", next(q["model"]["expr"] for q in r["data"] if q["model"].get("expr")))
        print("   for:", r.get("for"), "| noDataState:", r.get("noDataState"), "| severity:", r.get("labels", {}).get("severity"))

st, pol = api("GET", "/api/v1/provisioning/policies")
print("\n=== 策略路由（cluster 标签 → 接收器） ===")
print("   default:", pol.get("receiver"))
for rt in pol.get("routes", []):
    print("   cluster=%s -> %s" % (rt.get("object_matchers"), rt.get("receiver")))

# ---------- B) 近 96h 钉钉投递错误 ----------
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=15)


def run(cmd, timeout=90):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode("utf-8", "replace"), e.read().decode("utf-8", "replace")


out, err = run("docker logs grafana --since 96h 2>&1 | grep -iE 'dingding|dingtalk|errcode|notification.*(error|fail)|failed to (send|notify)' | tail -40")
print("\n=== B) Grafana 日志（96h，钉钉/通知相关） ===")
print(out.strip() or "(无匹配行 —— 即近 96 小时没有任何钉钉投递错误)")
if err.strip():
    print("stderr:", err.strip()[:200])

# ---------- C) 发送测试告警 ----------
print("\n=== C) 发送【测试】告警（cluster=moyoung-prod → 应路由到「魔样生产告警」） ===")
now = datetime.datetime.now(datetime.timezone.utc)
labels = {
    "alertname": "测试-生产告警群路由验证",
    "cluster": "moyoung-prod",
    "instance": "test-route-1029",
    "node": "10.0.10.3",
    "severity": "critical",
    "job": "route-test",
}
annos = {
    "summary": "【测试】验证数据库告警→生产告警群→钉钉 全链路",
    "description": "这是一条人工触发的测试告警（10-29 数据库告警核查），无需处理，稍后将自动恢复。",
}
fire = [{"labels": labels, "annotations": annos,
         "startsAt": now.strftime("%Y-%m-%dT%H:%M:%S.000Z")}]
st, resp = api("POST", "/api/alertmanager/grafana/api/v2/alerts", fire)
print("POST firing ->", st)

print("等待 45s（group_wait=30s + 投递）...")
time.sleep(45)
out, _ = run("docker logs grafana --since 3m 2>&1 | grep -iE 'dingding|dingtalk|errcode|notif' | tail -30")
print("--- 投递后日志 ---")
print(out.strip() or "(无匹配行)")

# ---------- D) resolved ----------
ends = now.strftime("%Y-%m-%dT%H:%M:%S.000Z")
fire[0]["endsAt"] = ends
st, resp = api("POST", "/api/alertmanager/grafana/api/v2/alerts", fire)
print("\nPOST resolved ->", st)
time.sleep(45)
out, _ = run("docker logs grafana --since 3m 2>&1 | grep -iE 'dingding|dingtalk|errcode|notif' | tail -30")
print("--- resolved 后日志 ---")
print(out.strip() or "(无匹配行)")

# 清理确认
st, alerts = api("GET", "/api/alertmanager/grafana/api/v2/alerts")
mine = [a for a in alerts if a.get("labels", {}).get("alertname") == "测试-生产告警群路由验证"]
print("\n剩余测试告警条数（应为 0 或即将过期）:", len(mine))
c.close()
print("done.")

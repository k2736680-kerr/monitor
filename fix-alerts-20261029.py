# -*- coding: utf-8 -*-
"""
2026-10-29 Grafana 告警修复脚本
1) 备份当前全部告警规则 -> backup-20261029/alert-rules.json
2) 修复 4 条离线规则：up ... == 0  ->  == bool 0（过滤器写法配 gt 0 阈值永不触发）
3) 新建 prod-postgres-down（照抄 prod-mysql-down 模式）
注意事项（来自 09-28 变更快照）：
- 更新 provisioning 托管对象：PUT body 必须带 provenance: "api"，不要加 X-Disable-Provenance 头
- 创建新对象：POST 不带 provenance
- 不走代理（宿主 Mihomo 会劫持）
"""
import json
import os
import sys
import time
import urllib.request
import base64

GRAFANA = "http://10.0.30.155:3002"
AUTH = base64.b64encode(b"admin:34125789").decode()
HDRS = {"Authorization": "Basic " + AUTH, "Content-Type": "application/json"}
BASE = os.path.dirname(os.path.abspath(__file__))
BK = os.path.join(BASE, "backup-20261029")

# 清空代理，避免宿主/本机代理劫持
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def req(method, path, body=None, extra_headers=None):
    h = dict(HDRS)
    if extra_headers:
        h.update(extra_headers)
    data = json.dumps(body).encode("utf-8") if body is not None else None
    r = urllib.request.Request(GRAFANA + path, data=data, headers=h, method=method)
    try:
        with opener.open(r, timeout=30) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return resp.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"raw": raw}


def main():
    os.makedirs(BK, exist_ok=True)

    # ---------- 1) 备份 ----------
    st, rules = req("GET", "/api/v1/provisioning/alert-rules")
    assert st == 200 and isinstance(rules, list), (st, rules)
    with open(os.path.join(BK, "alert-rules.json"), "w", encoding="utf-8") as f:
        json.dump(rules, f, ensure_ascii=False, indent=2)
    print("[backup] %d rules -> backup-20261029/alert-rules.json" % len(rules))

    by_uid = {r["uid"]: r for r in rules}

    # ---------- 2) 修复 4 条离线规则 ----------
    fixes = ["warehouse-instance-down", "moyoung-instance-down",
             "prod-instance-down", "uptime-probe-down"]
    for uid in fixes:
        rule = by_uid[uid]
        a = rule["data"][0]["model"]
        old = a["expr"]
        if "== bool 0" in old:
            print("[%s] already correct, skip" % uid)
            continue
        assert old.rstrip().endswith("== 0"), "unexpected expr: " + old
        a["expr"] = old[: old.rindex("== 0")] + "== bool 0"
        body = dict(rule)
        body["provenance"] = "api"  # 更新托管对象必须带，且不加 X-Disable-Provenance
        st, resp = req("PUT", "/api/v1/provisioning/alert-rules/" + uid, body)
        print("[%s] PUT -> %s %s" % (uid, st, json.dumps(resp, ensure_ascii=False)[:120]))
        if st != 200:
            print("  FAILED, abort."); sys.exit(1)

    # ---------- 3) 新建 prod-postgres-down ----------
    mysql_rule = by_uid["prod-mysql-down"]
    new_rule = json.loads(json.dumps(mysql_rule))  # deep copy
    new_rule.pop("id", None)
    new_rule.pop("provenance", None)  # 创建新对象不带 provenance
    new_rule["uid"] = "prod-postgres-down"
    new_rule["title"] = "生产 PostgreSQL 不可用"
    for q in new_rule["data"]:
        if q["refId"] == "A":
            q["model"]["expr"] = 'pg_up{job="moyoung-postgres"}'
    new_rule["annotations"] = {
        "dashboard_url": "http://10.0.30.155:3002/d/moyoung-prod-server-metrics/moyoung-production-server-metrics?var-node=10.0.10.3",
        "description": "pg_up < 1 或指标缺失。主机 10.0.10.3（mac-studio PostgreSQL）。请检查 postgres 服务 / postgres_exporter(:9187)。",
        "summary": "生产 PostgreSQL {{ $labels.instance }} 不可用",
    }
    st, resp = req("POST", "/api/v1/provisioning/alert-rules", new_rule)
    print("[prod-postgres-down] POST -> %s %s" % (st, json.dumps(resp, ensure_ascii=False)[:160]))
    if st not in (200, 201):
        sys.exit(1)

    print("\nall changes applied, waiting 45s for re-evaluation ...")
    time.sleep(45)

    # ---------- 4) 验证 ----------
    st, rules2 = req("GET", "/api/v1/provisioning/alert-rules")
    by2 = {r["uid"]: r for r in rules2}
    print("\n[verify] total rules: %d" % len(rules2))
    for uid in fixes + ["prod-postgres-down"]:
        r = by2.get(uid)
        if not r:
            print("  %-28s MISSING!" % uid); continue
        expr = next(q["model"].get("expr", "") for q in r["data"] if q["model"].get("expr"))
        print("  %-28s %s" % (uid, expr))

    st, state = req("GET", "/api/prometheus/grafana/api/v1/rules")
    print("\n[verify] live evaluation states:")
    for g in state["data"]["groups"]:
        for rule in g.get("rules", []):
            n = rule.get("name", "")
            if n in ("Instance down", "Moyoung 服务器离线", "生产服务器离线",
                     "探针服务离线（Uptime Kuma）", "生产 MySQL 不可用", "生产 PostgreSQL 不可用"):
                states = ["%s=%s" % (a.get("labels", {}).get("instance", "?"), a.get("state"))
                          for a in rule.get("alerts", [])] or ["(no instances)"]
                print("  %-28s rule=%s health=%s | %s" % (n, rule.get("state"), rule.get("health"), "; ".join(states)))
    with open(os.path.join(BASE, "verify-state-20261029.json"), "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)
    print("\ndone.")


if __name__ == "__main__":
    main()

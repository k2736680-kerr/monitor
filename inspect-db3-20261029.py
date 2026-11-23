# -*- coding: utf-8 -*-
"""解析 grafana.db 接触点真实 URL（嵌套在 alertmanager_config 下）并与文档基线比对"""
import sqlite3
import json
import re

DB = r"D:\AutoTestTools\Projects\监控\grafana-copy.db"
DOC_PROD_SUFFIX = "2ace1bff6409"  # 项目理解.md §5：Uptime「魔样集群告警」指向生产告警群的 token 尾号

con = sqlite3.connect(DB)
cur = con.cursor()
for (txt,) in cur.execute("SELECT alertmanager_configuration FROM alert_CONFIGURATION ORDER BY id DESC LIMIT 1"):
    top = json.loads(txt)
cfg = top.get("alertmanager_config", {})
print("=== alertmanager_config keys ===")
print(list(cfg.keys()))
print("\n=== routes ===")
print(json.dumps(cfg.get("route", {}), ensure_ascii=False, indent=1)[:800])

print("\n=== Grafana contact points (真实 URL) ===")
graf = {}
for rcv in cfg.get("receivers", []):
    name = rcv.get("name")
    for integ in (rcv.get("grafana_managed_receivers") or []):
        st = integ.get("settings") or {}
        url = st.get("url", "")
        tok = url.split("access_token=")[1].split("&")[0] if "access_token=" in url else ""
        title = st.get("title", "")
        msg = st.get("message", "")
        graf[name] = tok
        print("  [%s] type=%s" % (name, integ.get("type")))
        print("     token=%s...%s (len=%d)" % (tok[:8], tok[-8:], len(tok)))
        print("     URL 含 secret 加签参数: %s" % ("是" if ("secret" in url or "&sign=" in url) else "否（纯关键词模式）"))
        print("     msgType=%s title=%r" % (st.get("msgType"), title))
        print("     title 含『云监控』关键词: %s" % ("云监控" in title))
        print("     message 引用模板: %s" % ("moyoung.cluster.message" in (msg or "")))
con.close()

print("\n=== 比对 ===")
prod = graf.get("魔样生产告警", "")
clus = graf.get("魔样集群告警", "")
ops = graf.get("运营平台告警", "")
print("  魔样生产告警  token 尾号 ...%s  vs 文档基线(Uptime→生产告警群) ...%s => %s" % (
    prod[-12:], DOC_PROD_SUFFIX, "同一个群 ✅" if prod.endswith(DOC_PROD_SUFFIX) else "不同 ⚠️"))
print("  魔样集群告警  token 尾号 ...%s（应不同于生产群）=> %s" % (
    clus[-12:], "正常，独立token ✅" if clus and clus != prod else "与生产群相同 ⚠️"))
print("  运营平台告警  token 尾号 ...%s（应不同于生产群）=> %s" % (
    ops[-12:], "正常，独立token ✅" if ops and ops != prod else "与生产群相同 ⚠️"))

# -*- coding: utf-8 -*-
"""探查 grafana.db：alert_notification 表 + alertmanager_configuration JSON 结构"""
import sqlite3
import json
import re

DB = r"D:\AutoTestTools\Projects\监控\grafana-copy.db"
con = sqlite3.connect(DB)
cur = con.cursor()

print("=== alert_notification schema ===")
for r in cur.execute("PRAGMA table_info(alert_notification)"):
    print(" ", r)

print("\n=== alert_notification rows ===")
rows = list(cur.execute("SELECT * FROM alert_notification"))
cols = [d[0] for d in cur.description]
print("cols:", cols)
for row in rows:
    d = dict(zip(cols, row))
    s = json.dumps(d, ensure_ascii=False, default=str)
    s = re.sub(r'(access_token=)([0-9a-f]{8})[0-9a-f]+([0-9a-f]{8})', r'\1\2...\3', s)
    print(s[:800])
    print("---")

print("\n=== alertmanager_configuration JSON top-level keys ===")
for (txt,) in cur.execute("SELECT alertmanager_configuration FROM alert_configuration"):
    cfg = json.loads(txt)
    print("keys:", list(cfg.keys()))
    print("receivers count:", len(cfg.get("receivers", [])))
    for rcv in cfg.get("receivers", []):
        print("  receiver:", rcv.get("name"), "| keys:", list(rcv.keys()))
        for integ in rcv.get("grafana_managed_receivers", []) or []:
            print("    integration type:", integ.get("type"), "| settings keys:", list((integ.get("settings") or {}).keys()))
    print("route:", json.dumps(cfg.get("route", {}), ensure_ascii=False)[:400])

con.close()

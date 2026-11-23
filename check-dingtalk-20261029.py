# -*- coding: utf-8 -*-
"""核对钉钉 webhook：Grafana 接入点 vs Uptime 通知器 是否指向同一个群"""
import json
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=15)

def run(cmd, timeout=60):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode("utf-8", "replace"), e.read().decode("utf-8", "replace")

# ---------- 1) Uptime Kuma 通知器：容器已迁走（uptime.moyoung.com），无法本地查库。
# 基线用文档记载（项目理解.md §5）：生产告警群 token 尾号 2ace1bff6409
print("=== Uptime Kuma: 容器已迁至 uptime.moyoung.com，用文档基线比对 ===")
DOC_PROD_SUFFIX = "2ace1bff6409"
kuma_tokens = {}

# ---------- 2) grafana.db 读取（已有缓存则跳过传输） ----------
import os
DB = r"D:\AutoTestTools\Projects\监控\grafana-copy.db"
if not os.path.exists(DB) or os.path.getsize(DB) < 1000:
    out, err = run("docker exec grafana stat -c '%s' /var/lib/grafana/grafana.db")
    print("\ngrafana.db size:", out.strip(), "stderr:", err.strip()[:100])
    i, o, e = c.exec_command("docker exec grafana cat /var/lib/grafana/grafana.db", timeout=300)
    data = o.read()
    errtxt = e.read().decode("utf-8", "replace")
    print("transferred %d bytes, stderr=%s" % (len(data), errtxt[:100]))
    with open(DB, "wb") as f:
        f.write(data)
c.close()

# ---------- 3) 本地解析 grafana.db ----------
import sqlite3
con = sqlite3.connect(r"D:\AutoTestTools\Projects\监控\grafana-copy.db")
cur = con.cursor()
tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'")]
print("\ngrafana.db tables (alerting related):",
      [t for t in tables if "alert" in t or "notification" in t])

# contact points 在 alert_configuration.alertmanager_configuration 的 JSON 里
rows = list(cur.execute(
    "SELECT alertmanager_configuration FROM alert_configuration ORDER BY id DESC"))
print("alert_configuration rows:", len(rows))
import re
cfg_txt = ""
for (txt,) in rows[:1]:
    cfg_txt = txt if isinstance(txt, str) else txt.decode("utf-8", "replace")
cfg = json.loads(cfg_txt)
print("\n=== Grafana contact points (真实 URL) ===")
graf_tokens = {}
for rcv in cfg.get("receivers", []):
    for integ in rcv.get("grafana_managed_receivers", []):
        st = integ.get("settings", {}) or {}
        url = st.get("url", "")
        name = rcv.get("name")
        tok = ""
        if "access_token=" in url:
            tok = url.split("access_token=")[1].split("&")[0]
        has_secret = "secret" in url or st.get("secret")
        graf_tokens[name] = tok
        print("  %-12s type=%s token=%s...%s len=%d url含secret=%s title含云监控=%s" % (
            name, integ.get("type"), tok[:8], tok[-6:], len(tok), has_secret,
            "云监控" in (st.get("title", "") or "")))

# ---------- 4) 比对 ----------
print("\n=== 比对结果 ===")
prod_grafana = graf_tokens.get("魔样生产告警", "")
print("  Grafana[魔样生产告警] token 尾号 = ...%s" % prod_grafana[-12:] if prod_grafana else "  Grafana[魔样生产告警] token 为空!")
if prod_grafana:
    print("  文档基线[Uptime 生产告警群] 尾号 = ...%s" % DOC_PROD_SUFFIX)
    print("  => %s" % ("SAME GROUP ✅ 同一个生产告警群" if prod_grafana.endswith(DOC_PROD_SUFFIX)
                      else "DIFFERENT ⚠️ 需人工确认群归属"))
con.close()

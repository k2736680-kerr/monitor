# -*- coding: utf-8 -*-
"""寻找 Grafana 加密密钥：docker env + grafana.ini + data_keys 表"""
import json
import base64
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=15)


def run(cmd, timeout=60):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode("utf-8", "replace"), e.read().decode("utf-8", "replace")


out, _ = run("docker inspect grafana --format '{{json .Config.Env}}'")
env = json.loads(out.strip())
print("=== grafana env（安全相关） ===")
for e in env:
    if any(k in e.upper() for k in ("SECRET", "KEY", "PASSWORD", "ENCRYPT")):
        # 脱敏显示
        k = e.split("=", 1)[0]
        v = e.split("=", 1)[1] if "=" in e else ""
        print("  %s=%s...(%d chars)" % (k, v[:4], len(v)))

out, _ = run("docker exec grafana sh -c 'cat /etc/grafana/grafana.ini 2>/dev/null | grep -iE \"encryption|secret_key|\\[security\\]|\\[secrets\\]\" '")
print("\n=== grafana.ini 安全相关 ===")
print(out.strip() or "(无匹配)")

out, _ = run("docker exec grafana sh -c 'ls -la /etc/grafana/ 2>/dev/null'")
print("\n=== /etc/grafana/ ===")
print(out.strip()[:800])

# data_keys 表
import sqlite3
con = sqlite3.connect(r"D:\AutoTestTools\Projects\监控\grafana-copy.db")
cur = con.cursor()
print("\n=== data_keys 表 ===")
try:
    for r in cur.execute("PRAGMA table_info(data_keys)"):
        print(" ", r)
    for row in cur.execute("SELECT * FROM data_keys"):
        cols = [d[0] for d in cur.description]
        d = dict(zip(cols, row))
        for k, v in d.items():
            s = str(v)
            print("  %s = %s" % (k, s[:80] + ("...(len=%d)" % len(s) if len(s) > 80 else "")))
except Exception as ex:
    print("  error:", ex)
con.close()

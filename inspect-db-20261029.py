# -*- coding: utf-8 -*-
"""探查：docker 容器名 + alert_configuration 表结构 + kuma 通知器"""
import json
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=15)

def run(cmd, timeout=60):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode("utf-8", "replace"), e.read().decode("utf-8", "replace")

out, _ = run("docker ps --format '{{.Names}}\t{{.Image}}\t{{.Status}}'")
print("=== containers ===")
print(out)

c.close()

import sqlite3
con = sqlite3.connect(r"D:\AutoTestTools\Projects\监控\grafana-copy.db")
cur = con.cursor()
print("=== alert_configuration schema ===")
for r in cur.execute("PRAGMA table_info(alert_configuration)"):
    print(" ", r)
print("=== alert_configuration row count ===")
print(list(cur.execute("SELECT count(*) FROM alert_configuration")))
con.close()

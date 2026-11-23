# -*- coding: utf-8 -*-
"""拉回两份 compose，确认钉钉 OAuth 用户（unionId + email）"""
import json
import sqlite3
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=15)
sftp = c.open_sftp()
sftp.get("/data/stacks/grafana/docker-compose.yaml", r"D:\AutoTestTools\Projects\监控\grafana-compose.yaml")
sftp.get("/data/stacks/jenkins-dingtalk-oidc/docker-compose.yaml", r"D:\AutoTestTools\Projects\监控\oidc-compose.yaml")
# 只抽 user / user_auth，避免再搬 40MB
i, o, e = c.exec_command(
    "docker exec grafana sh -c 'command -v sqlite3 || echo NO_SQLITE'", timeout=30)
print("sqlite3:", o.read().decode().strip())
# grafana 镜像里没有 sqlite 就用 python 在容器外：把两张表 dump 成 SQL
i, o, e = c.exec_command(
    "docker exec grafana sh -c 'wc -c /var/lib/grafana/grafana.db'", timeout=30)
print("db size:", o.read().decode().strip())
sftp.close()
c.close()
print("compose saved")

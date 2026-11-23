# -*- coding: utf-8 -*-
"""查看 grafana compose 与 provisioning/alerting 目录（可能含明文 webhook URL）"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=15)


def run(cmd, timeout=60):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode("utf-8", "replace"), e.read().decode("utf-8", "replace")


out, _ = run("cat /data/stacks/grafana/docker-compose.yaml")
print("=== docker-compose.yaml ===")
print(out[:1500])

out, _ = run("ls -laR /etc/grafana/provisioning/alerting/ 2>/dev/null || docker exec grafana ls -laR /etc/grafana/provisioning/alerting/ 2>/dev/null")
print("\n=== provisioning/alerting/ ===")
print(out.strip()[:800])

out, _ = run("docker exec grafana sh -c 'ls -la /etc/grafana/provisioning/alerting/ && head -50 /etc/grafana/provisioning/alerting/* 2>/dev/null'")
print("\n=== alerting provisioning 内容（脱敏前 50 行/文件） ===")
print(out.strip()[:1500])
c.close()

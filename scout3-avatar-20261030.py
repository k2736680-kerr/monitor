# -*- coding: utf-8 -*-
"""确认 Grafana defaults.ini 里 gravatar 所属配置节，以及二进制里的 URL 模板"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=15)


def run(cmd, timeout=90):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode("utf-8", "replace"), e.read().decode("utf-8", "replace")


out, _ = run("docker exec grafana sh -c \"grep -n gravatar /usr/share/grafana/conf/defaults.ini\"")
print("=== defaults.ini gravatar 行号 ===")
print(out.strip())
# 打印所在 section：向上找最近的 [section]
out, _ = run("docker exec grafana sh -c \"awk 'BEGIN{s=\\\"\\\"} /^\\[/ {s=\\$0} /gravatar/ {print s \\\":\\\" \\$0}' /usr/share/grafana/conf/defaults.ini\"")
print("\n=== 所属 section ===")
print(out.strip())

out, _ = run("docker exec grafana sh -c \"strings /usr/share/grafana/bin/grafana 2>/dev/null | grep -i gravatar | head -20\" || docker exec grafana sh -c \"strings /usr/share/grafana/bin/grafana-server | grep -i gravatar | head -20\"")
print("\n=== 二进制 gravatar 字符串 ===")
print(out.strip()[:1500] or "(无)")

# 头像缓存目录
out, _ = run("docker exec grafana sh -c \"ls -la /var/lib/grafana/ | head -40; echo ---; find /var/lib/grafana -iname '*avatar*' -o -iname '*gravatar*' 2>/dev/null | head\"")
print("\n=== grafana 数据目录 / avatar 缓存 ===")
print(out.strip()[:1200])
c.close()

# -*- coding: utf-8 -*-
"""从 Grafana 二进制里抠出 gravatar URL 拼接格式"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=15)

cmd = r'''docker exec grafana sh -c "BIN=\$(ls /usr/share/grafana/bin/grafana* | head -1); echo BIN=\$BIN; strings \$BIN | grep -E 'gravatar.com|d=404|d=retro|size=200|avatar/%s|/%s\\?' " | head -40"'''
i, o, e = c.exec_command(cmd, timeout=90)
print(o.read().decode("utf-8", "replace")[:2500])
print(e.read().decode("utf-8", "replace")[:400])
c.close()

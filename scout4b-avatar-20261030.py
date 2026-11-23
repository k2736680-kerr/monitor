# -*- coding: utf-8 -*-
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=15)
cmd = "docker exec grafana sh -c 'strings /usr/share/grafana/bin/grafana | grep gravatar.com; echo ----; strings /usr/share/grafana/bin/grafana | grep -F \"d=404\"; echo ----; strings /usr/share/grafana/bin/grafana | grep -F \"size=200\"'"
i, o, e = c.exec_command(cmd, timeout=90)
print("OUT:")
print(o.read().decode("utf-8", "replace")[:3000])
print("ERR:")
print(e.read().decode("utf-8", "replace")[:500])
c.close()

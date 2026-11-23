# -*- coding: utf-8 -*-
import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=20)
i, o, e = c.exec_command("sed -n '1,80p' /data/stacks/grafana/docker-compose.yaml", timeout=30)
print(o.read().decode())
c.close()

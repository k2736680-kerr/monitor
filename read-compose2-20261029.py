# -*- coding: utf-8 -*-
"""读取 compose 剩余部分与容器挂载"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=15)

i, o, e = c.exec_command("cat /data/stacks/grafana/docker-compose.yaml | tail -30; echo ---MOUNTS---; "
                         "docker inspect grafana --format '{{json .Mounts}}'", timeout=60)
print(o.read().decode("utf-8", "replace")[:2500])
c.close()

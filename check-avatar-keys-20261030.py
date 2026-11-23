# -*- coding: utf-8 -*-
import json
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=15)
i, o, e = c.exec_command(
    "python3 -c \"import json; d=json.load(open('/data/stacks/jenkins-dingtalk-oidc/data/avatars.json')); print('\\n'.join(sorted(d)))\"",
    timeout=30,
)
print("KEYS:")
print(o.read().decode())
print(e.read().decode()[:400])
i, o, e = c.exec_command("docker logs jenkins-dingtalk-oidc --since 5m 2>&1 | tail -30", timeout=30)
print("LOGS:")
print(o.read().decode()[-2000:])
c.close()

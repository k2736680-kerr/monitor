# -*- coding: utf-8 -*-
"""确认个人菜单第二行是 user.login 还是别的字段。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=20)
cmd = r"""docker exec grafana sh -c 'grep -a -o "login[^,]\\{0,40\\}name[^,]\\{0,40\\}" /usr/share/grafana/public/build/1481.02bafd96779dede4dcdb.js | head -20'"""
i, o, e = c.exec_command(cmd, timeout=60)
print(o.read().decode("utf-8", "replace")[:1500])
print(e.read().decode()[:300])
c.close()

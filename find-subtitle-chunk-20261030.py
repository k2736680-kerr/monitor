# -*- coding: utf-8 -*-
"""定位个人菜单 subTitle 所在的前端包。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=20)
cmd = r"""docker exec grafana sh -c 'grep -l subTitle /usr/share/grafana/public/build/*.js.map | head -20'"""
i, o, e = c.exec_command(cmd, timeout=90)
print(o.read().decode()[:2000])
print(e.read().decode()[:300])
c.close()

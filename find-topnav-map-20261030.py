# -*- coding: utf-8 -*-
"""在 sourcemap 里定位 TopNavBarMenu，并抽出个人菜单渲染 subTitle 的压缩代码。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=20)
script = r'''
docker exec grafana sh -c "grep -l TopNavBarMenu /usr/share/grafana/public/build/*.js.map"
'''
i, o, e = c.exec_command(script, timeout=90)
print("MAPS")
print(o.read().decode()[:1500])
print(e.read().decode()[:200])
c.close()

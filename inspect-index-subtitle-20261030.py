# -*- coding: utf-8 -*-
"""看 Grafana 首页模板怎么引脚本，以及个人菜单里 subTitle 的压缩写法。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=20)


def run(cmd, timeout=60):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode("utf-8", "replace"), e.read().decode("utf-8", "replace")


out, err = run("docker exec grafana sh -c 'ls /usr/share/grafana/public/views; echo ---; wc -l /usr/share/grafana/public/views/index.html'")
print(out, err[:200])
out, err = run("docker exec grafana sh -c 'grep -n script /usr/share/grafana/public/views/index.html | head -40'")
print("SCRIPTS\n", out[:2500])
out, err = run("docker exec grafana sh -c 'grep -o \".\\{0,60\\}subTitle.\\{0,80\\}\" /usr/share/grafana/public/build/1481.02bafd96779dede4dcdb.js | head -15'")
print("SUB\n", out[:2000], err[:200])
c.close()

# -*- coding: utf-8 -*-
"""在 Grafana 前端里定位个人菜单如何渲染 name / login。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=20)


def run(cmd, timeout=90):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode("utf-8", "replace"), e.read().decode("utf-8", "replace")


out, _ = run("docker exec grafana sh -c 'ls /usr/share/grafana/public/build | head -20; echo ---; ls /usr/share/grafana/public/build | wc -l'")
print(out[:800])
# 个人菜单里「启用 kiosk」的英文 key 是 Enable kiosk mode。先在 locale 确认，再在 js 里找 ProfileButton 的 description/login。
out, _ = run("docker exec grafana sh -c \"grep -l 'kiosk mode' /usr/share/grafana/public/build/*.js 2>/dev/null | head\"")
print("js files:", out.strip()[:500])
c.close()

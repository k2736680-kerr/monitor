# -*- coding: utf-8 -*-
"""定位个人菜单和资料页里渲染 login 的前端包。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=20)


def run(cmd, timeout=120):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode("utf-8", "replace"), e.read().decode("utf-8", "replace")


out, err = run("docker exec grafana sh -c 'grep -l TopNavBarMenu /usr/share/grafana/public/build/*.js.map'")
print("TOPNAV MAPS:\n", out[:800], err[:200])
out, err = run("docker exec grafana sh -c 'grep -l edit-user-profile-username /usr/share/grafana/public/build/*.js | head'")
print("PROFILE JS:\n", out[:800], err[:200])
out, err = run("grep -n LOGIN_ATTRIBUTE_PATH /data/stacks/grafana/docker-compose.yaml")
print("COMPOSE:\n", out)
c.close()

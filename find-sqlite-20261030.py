# -*- coding: utf-8 -*-
"""外部用户 API 改不了登录名。找一个能写 grafana.db 的办法，把 login 改成显示名。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=20)


def run(cmd, timeout=60):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode("utf-8", "replace"), e.read().decode("utf-8", "replace")


out, err = run("command -v python3; command -v sqlite3; docker images --format '{{.Repository}}:{{.Tag}}' | head -40")
print(out)
print(err[:200])
c.close()

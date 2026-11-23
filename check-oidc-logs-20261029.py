# -*- coding: utf-8 -*-
"""查 jenkins-dingtalk-oidc 桥的登录日志（谁在用钉钉登录）"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=15)


def run(cmd, timeout=60):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode("utf-8", "replace"), e.read().decode("utf-8", "replace")


# 容器创建时间（判断日志覆盖范围）
out, _ = run("docker inspect jenkins-dingtalk-oidc --format '{{.Created}}' ; docker inspect grafana --format '{{.Created}}'")
print("=== 容器创建时间 ===")
print(out.strip())

# OIDC 桥日志：登录/授权记录
out, _ = run("docker logs jenkins-dingtalk-oidc 2>&1 | grep -iE 'login|auth|token|user|code' | tail -40")
print("\n=== jenkins-dingtalk-oidc 日志（auth 相关） ===")
print(out.strip()[:3000] or "(无)")

# Grafana 当前容器（10-28 重建）完整日志里的登录行
out, _ = run("docker logs grafana 2>&1 | grep -iE 'successful|signed|oauth.*(succ|fail|err)|BG ' | tail -20")
print("\n=== grafana 日志（登录成功/失败） ===")
print(out.strip()[:2000] or "(无)")
c.close()

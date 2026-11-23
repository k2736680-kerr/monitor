# -*- coding: utf-8 -*-
"""查钉钉登录链路：OIDC 桥容器配置 + Grafana OAuth 登录历史"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=15)


def run(cmd, timeout=60):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode("utf-8", "replace"), e.read().decode("utf-8", "replace")


# 1) OIDC 桥容器：配置与环境（看钉钉用户映射 / 白名单）
out, _ = run("docker inspect jenkins-dingtalk-oidc --format '{{json .Config.Env}}'")
print("=== jenkins-dingtalk-oidc env ===")
import json
try:
    for e in json.loads(out.strip()):
        k = e.split("=", 1)[0]
        v = e.split("=", 1)[1] if "=" in e else ""
        if any(s in k.upper() for s in ("SECRET", "KEY", "TOKEN", "PASSWORD")):
            print("  %s=%s...(%d)" % (k, v[:4], len(v)))
        else:
            print("  %s=%s" % (k, v[:120]))
except Exception as ex:
    print("parse fail:", ex, out[:300])

out, _ = run("docker inspect jenkins-dingtalk-oidc --format '{{json .Mounts}}'")
print("\n=== mounts ===")
print(out.strip()[:500])

# 2) Grafana 日志里的 OAuth 登录记录（谁在用钉钉登录）
out, _ = run("docker logs grafana --since 720h 2>&1 | grep -iE 'oauth|login' | grep -viE 'GET /api|login/generic_oauth \\(' | tail -30")
print("\n=== Grafana 日志 OAuth/login 相关（30 天） ===")
print(out.strip()[:3000] or "(无)")

# 3) user_auth 表：每个用户的认证方式
out, _ = run("docker exec grafana sh -c 'sqlite3 /var/lib/grafana/grafana.db \"SELECT user_id, auth_module, created FROM user_auth;\"' 2>/dev/null || echo no-sqlite3")
print("\n=== user_auth（若可用） ===")
print(out.strip()[:800])
c.close()

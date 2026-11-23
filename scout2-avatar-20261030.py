# -*- coding: utf-8 -*-
"""侦察2：桥的构建方式 + Go 源码路径 + gravatar_url 配置节"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=15)


def run(cmd, timeout=60):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode("utf-8", "replace"), e.read().decode("utf-8", "replace")


print("=== Dockerfile ===")
out, _ = run("cat /data/stacks/jenkins-dingtalk-oidc/Dockerfile")
print(out.strip())
print("\n=== run.sh ===")
out, _ = run("cat /data/stacks/jenkins-dingtalk-oidc/run.sh")
print(out.strip())
print("\n=== docker-compose.yaml ===")
out, _ = run("cat /data/stacks/jenkins-dingtalk-oidc/docker-compose.yaml")
print(out.strip())
print("\n=== .env（脱敏） ===")
out, _ = run("cat /data/stacks/jenkins-dingtalk-oidc/.env")
for line in out.strip().splitlines():
    k, _, v = line.partition("=")
    if any(s in k for s in ("SECRET", "KEY", "TOKEN")):
        print("  %s=%s...(%d)" % (k, v[:4], len(v)))
    else:
        print("  %s=%s" % (k, v))

print("\n=== 二进制里的 Go 源码路径（module 信息） ===")
out, _ = run("strings /data/stacks/jenkins-dingtalk-oidc/jenkins-dingtalk-oidc | grep -E '\\.go$' | sort -u | head -30")
print(out.strip()[:1500])
out, _ = run("strings /data/stacks/jenkins-dingtalk-oidc/jenkins-dingtalk-oidc | grep -oE 'github\\.com/[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+' | sort | uniq -c | sort -rn | head -10")
print("\n=== 依赖模块 ===")
print(out.strip()[:500])
out, _ = run("strings /data/stacks/jenkins-dingtalk-oidc/jenkins-dingtalk-oidc | grep -oE 'api\\.dingtalk\\.com[a-zA-Z0-9/._-]*|login\\.dingtalk\\.com[a-zA-Z0-9/._-]*|oapi\\.dingtalk\\.com[a-zA-Z0-9/._-]*' | sort -u")
print("\n=== 调用的钉钉端点 ===")
print(out.strip()[:600])

print("\n=== 全盘找 Go 源码 ===")
out, _ = run("find / -name '*.go' -not -path '/proc/*' -not -path '/sys/*' -not -path '/usr/lib/go*' -not -path '/usr/local/go*' 2>/dev/null | grep -vi docker | head -20")
print(out.strip()[:800] or "(无)")
out, _ = run("ls /home/kerr/ 2>/dev/null; ls /home/kerr/Projects 2>/dev/null")
print("\n=== /home/kerr ===")
print(out.strip()[:600])

print("\n=== grafana.ini gravatar 配置节上下文 ===")
out, _ = run("docker exec grafana sh -c \"sed -n '380,400p' /etc/grafana/grafana.ini\"")
print(out.strip()[:800])
c.close()

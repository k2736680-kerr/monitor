# -*- coding: utf-8 -*-
"""找 secret_key 的真实值：compose 文件、运行时环境、数据卷"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=15)


def run(cmd, timeout=60):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode("utf-8", "replace"), e.read().decode("utf-8", "replace")


# 1) 容器完整环境变量
out, _ = run("docker inspect grafana --format '{{range .Config.Env}}{{println .}}{{end}}'")
print("=== 全部 env 变量名 ===")
for line in out.strip().splitlines():
    print(" ", line.split("=")[0])

# 2) compose / 启动配置
out, _ = run("docker inspect grafana --format '{{json .Config.Labels}}'")
print("\n=== labels ===")
print(out.strip()[:600])

# 3) 数据卷查找 compose 文件
out, _ = run("ls -la /data/stacks/ 2>/dev/null")
print("\n=== /data/stacks/ ===")
print(out.strip()[:600])

out, _ = run("grep -rn 'GF_SECURITY_SECRET_KEY\\|secret_key' /data/stacks/*.yml /data/stacks/*.yaml /data/stacks/.env 2>/dev/null | head -5")
print("\n=== compose 中的 secret_key ===")
if out.strip():
    for l in out.strip().splitlines():
        k, _, v = l.partition("=")
        print(" ", (k + "=" + v[:4] + "...") if len(v) > 8 else l)
else:
    print(" (未找到)")

# 4) grafana 进程内存中的环境（PID 1 env 与 Config.Env 相同，跳过）
# 5) 尝试从 ini 中被注释的行外找——看看是否有 custom.ini
out, _ = run("docker exec grafana sh -c 'ls /etc/grafana/provisioning/ 2>/dev/null; find / -maxdepth 3 -name \"*.ini\" 2>/dev/null | grep -v proc | head'")
print("\n=== 其他 ini 文件 ===")
print(out.strip()[:400])
c.close()

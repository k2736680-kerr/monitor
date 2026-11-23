"""在已装面板里找宝塔安装 Docker 用的脚本地址。只读。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.56", 22, "kerr", "kerr198", timeout=20,
          allow_agent=False, look_for_keys=False)
cmd = r"""echo kerr198 | sudo -S -p '' bash -c '
grep -RIn --binary-files=without-match "install_docker\|docker_install\|install/docker" /www/server/panel --include=*.py --include=*.json --include=*.conf 2>/dev/null | head -30
'"""
_in, stdout, stderr = c.exec_command(cmd, timeout=40, get_pty=False)
print(stdout.read().decode("utf-8", "replace")[:4000])
c.close()

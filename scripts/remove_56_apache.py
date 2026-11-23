"""停用并卸载 Apache 与 pgAdmin。不动 ComfyUI、PostgreSQL、防火墙。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.56", 22, "kerr", "kerr198", timeout=20,
          allow_agent=False, look_for_keys=False)
cmd = r"""echo kerr198 | sudo -S -p '' bash -c '
set -e
export DEBIAN_FRONTEND=noninteractive
echo === comfy before ===
supervisorctl status
systemctl disable --now apache2
apt-get purge -y apache2 apache2-bin apache2-data apache2-utils libapache2-mod-wsgi-py3 pgadmin4-server pgadmin4-web
apt-get autoremove -y
echo === left ===
dpkg -l | awk "/^ii/ && \$2 ~ /apache2|pgadmin|wsgi/ {print \$2}" || true
echo === port 80 ===
ss -lnt | awk "\$4 ~ /:80\$/" || echo PORT80_FREE
echo === comfy after ===
supervisorctl status
'"""
_in, stdout, stderr = c.exec_command(cmd, timeout=300, get_pty=False)
print(stdout.read().decode("utf-8", "replace")[-6000:])
err = stderr.read().decode("utf-8", "replace")
if err.strip() and "password" not in err.lower():
    print("[stderr tail]", err[-800:])
print("[exit]", stdout.channel.recv_exit_status())
c.close()

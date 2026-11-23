"""56 现状复检：只读。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.56", 22, "kerr", "kerr198", timeout=20,
          allow_agent=False, look_for_keys=False)
cmd = r"""echo kerr198 | sudo -S -p '' bash -c '
echo === comfy ===
supervisorctl status
echo === docker ===
systemctl is-active docker
docker --version
echo === ufw ===
ufw status | head -20
echo === ports ===
ss -lnt | awk "\$4 ~ /:(22|80|5432|8188|8189|37078)\$/"
echo === gone ===
dpkg -l | awk "/^ii/ && \$2 ~ /^(apache2|postgresql-17|pgadmin4)/ {print \$2}" || true
echo === panel ===
pgrep -af BT-Panel | head -2
'"""
_in, stdout, stderr = c.exec_command(cmd, timeout=30, get_pty=False)
print(stdout.read().decode("utf-8", "replace"))
c.close()

"""安装完成后的总核对。只读。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.56", 22, "kerr", "kerr198", timeout=20,
          allow_agent=False, look_for_keys=False)
cmd = r"""echo kerr198 | sudo -S -p '' bash -c '
echo === ufw ===
ufw status verbose
echo === cis ===
systemctl is-enabled cis-iptables 2>&1 || true
systemctl is-active cis-iptables 2>&1 || true
echo === ports ===
ss -lntup | awk "NR==1 || /:22 |:80 |:5432|:8188|:8189|:37078/"
echo === pkgs ===
dpkg -l | awk "/^ii/ && \$2 ~ /^(apache2|postgresql|pgadmin)/ {print \$2}" || echo NONE
echo === docker ===
systemctl is-active docker
docker ps --format "{{.Names}} {{.Status}}" 
echo === comfy ===
supervisorctl status
echo === gpu ===
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader
echo === panel ===
ps -ef | awk "/BT-Panel/ && !/awk/"
'"""
_in, stdout, stderr = c.exec_command(cmd, timeout=40, get_pty=False)
print(stdout.read().decode("utf-8", "replace"))
c.close()

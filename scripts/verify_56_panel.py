"""安装后核对：ufw 是否启用、iptables 是否被改、面板进程有无代理、现有服务端口还在不在。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.56", 22, "kerr", "kerr198", timeout=20,
          allow_agent=False, look_for_keys=False)
cmd = r"""echo kerr198 | sudo -S -p '' bash -c '
echo === ufw ===
ufw status verbose 2>&1 | head -20
echo === systemctl ufw ===
systemctl is-active ufw; systemctl is-enabled ufw
echo === ports ===
ss -lntup | awk "NR==1 || /:80 |:5432|:8188|:8189|:37078|:22 /"
echo === procs ===
systemctl is-active apache2
systemctl is-active postgresql@17-main
supervisorctl status
echo === panel proxy ===
PID=$(pgrep -f "BT-Panel" | head -1)
echo PID=$PID
tr "\0" "\n" < /proc/$PID/environ | grep -i proxy || echo NO_PROXY
echo === persist ===
dpkg -l | awk "/^ii/ && \$2 ~ /iptables-persistent|netfilter-persistent|ufw/ {print \$2,\$3}"
ls /etc/iptables 2>/dev/null
systemctl list-units --type=service --all --no-pager | awk "/iptables|netfilter|ufw/"
echo === apache extra ===
apache2ctl -S 2>&1 | head -8
echo === local panel ===
curl -sk -o /dev/null -w "local:%{http_code}\n" --max-time 8 http://127.0.0.1:37078/24682b7e
'"""
_in, stdout, stderr = c.exec_command(cmd, timeout=40, get_pty=False)
print(stdout.read().decode("utf-8", "replace"))
err = stderr.read().decode("utf-8", "replace")
if err.strip() and "password" not in err.lower():
    print("[stderr]", err[:800])
c.close()

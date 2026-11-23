"""安装后只读核对 200：面板在听，原业务端口还在，防火墙没开。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.10.200", 22, "kerr", "moyoung0808", timeout=20,
          allow_agent=False, look_for_keys=False)
cmd = r"""echo moyoung0808 | sudo -S -p '' bash -c '
echo === key ports ===
ss -lnt | awk "NR>1 {print \$4}" | sed "s/.*://g" | grep -xE "22|80|443|5432|6379|8000|9100|39044" | sort -n | uniq
echo === panel ===
pgrep -c -f "BT-Panel"
echo === docker names ===
docker ps --format "{{.Names}}" | sort | tr "\n" " "
echo
echo === ufw ===
ufw status | head -1
echo === iptables ===
iptables -S INPUT
'"""
_in, stdout, stderr = c.exec_command(cmd, timeout=30, get_pty=False)
print(stdout.read().decode("utf-8", "replace"))
c.close()

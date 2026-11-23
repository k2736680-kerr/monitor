"""只追加一条：内网访问面板端口 37078。先看规则文件，再插入，最后核对规则数没少。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.56", 22, "kerr", "kerr198", timeout=20,
          allow_agent=False, look_for_keys=False)
cmd = r"""echo kerr198 | sudo -S -p '' bash -c '
set -e
echo === before ===
iptables -S INPUT
RULE="-A INPUT -s 10.0.0.0/8 -p tcp -m tcp --dport 37078 -j ACCEPT"
iptables -C INPUT -s 10.0.0.0/8 -p tcp -m tcp --dport 37078 -j ACCEPT 2>/dev/null \
  && echo ALREADY || iptables -A INPUT -s 10.0.0.0/8 -p tcp -m tcp --dport 37078 -j ACCEPT
echo === after ===
iptables -S INPUT
echo === rules file ===
systemctl cat cis-iptables.service
echo === conf dir ===
ls -l /etc/iptables /etc/cis 2>/dev/null || true
grep -RIn "8189" /etc --include=*.rules --include=*.sh --include=*.conf -l 2>/dev/null | head
'"""
_in, stdout, stderr = c.exec_command(cmd, timeout=40, get_pty=False)
print(stdout.read().decode("utf-8", "replace"))
err = stderr.read().decode("utf-8", "replace")
if err.strip() and "password" not in err.lower():
    print("[stderr]", err[:800])
c.close()

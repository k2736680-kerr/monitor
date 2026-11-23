"""把 37078 写进 /etc/cis-iptables.v4，只加一行，不重载防火墙。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.56", 22, "kerr", "kerr198", timeout=20,
          allow_agent=False, look_for_keys=False)
cmd = r"""echo kerr198 | sudo -S -p '' bash -c '
set -e
cp -a /etc/cis-iptables.v4 /etc/cis-iptables.v4.bak.20261104
grep -q -- "--dport 37078" /etc/cis-iptables.v4 || \
  sed -i "/--dport 8189 -j ACCEPT/a -A INPUT -s 10.0.0.0/8 -p tcp -m tcp --dport 37078 -j ACCEPT" /etc/cis-iptables.v4
echo === diff ===
diff -u /etc/cis-iptables.v4.bak.20261104 /etc/cis-iptables.v4 || true
echo === live still ===
iptables -S INPUT | grep 37078
'"""
_in, stdout, stderr = c.exec_command(cmd, timeout=30, get_pty=False)
print(stdout.read().decode("utf-8", "replace"))
err = stderr.read().decode("utf-8", "replace")
if err.strip() and "password" not in err.lower():
    print("[stderr]", err[:500])
c.close()

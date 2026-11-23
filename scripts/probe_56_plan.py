"""只读：PostgreSQL 那条连接是谁，以及还有谁依赖 apache/5432。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.56", 22, "kerr", "kerr198", timeout=20,
          allow_agent=False, look_for_keys=False)
cmd = r"""echo kerr198 | sudo -S -p '' bash -c '
echo === activity ===
sudo -u postgres psql -d agena -c "SELECT pid, usename, application_name, client_addr, state, backend_start, left(query,80) AS q FROM pg_stat_activity WHERE datname='\''agena'\'';"
echo === listeners 5432 80 ===
ss -lntp | awk "\$4 ~ /:(5432|80)\$/"
echo === who uses pg ===
grep -RIn --binary-files=without-match -E "5432|agena" /etc/supervisor /home/kerr /home/marko --include=*.conf --include=*.env --include=*.py --include=*.yml -l 2>/dev/null | head -20
echo === units wanted ===
systemctl is-enabled apache2 postgresql@17-main cis-iptables ufw
'"""
_in, stdout, stderr = c.exec_command(cmd, timeout=40, get_pty=False)
print(stdout.read().decode("utf-8", "replace")[:6000])
err = stderr.read().decode("utf-8", "replace")
if err.strip() and "password" not in err.lower():
    print("[stderr]", err[:400])
c.close()

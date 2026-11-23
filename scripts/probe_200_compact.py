"""只读：紧凑列出 200 的监听端口、容器、数据库。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.10.200", 22, "kerr", "moyoung0808", timeout=20,
          allow_agent=False, look_for_keys=False)
cmd = r"""echo moyoung0808 | sudo -S -p '' bash -c '
echo === tcp ports ===
ss -lnt | awk "NR>1 {print \$4}" | sed "s/.*://g" | sort -n | uniq -c
echo === docker ===
docker ps --format "{{.Names}} | {{.Status}} | {{.Ports}}"
echo === supervisor ===
supervisorctl status 2>&1 | head -40
echo === pg ===
sudo -u postgres psql -Atc "SELECT datname || \" \" || pg_size_pretty(pg_database_size(datname)) FROM pg_database ORDER BY pg_database_size(datname) DESC;"
echo === gpu ===
nvidia-smi --query-gpu=index,name,memory.used,utilization.gpu --format=csv,noheader
echo === ufw bin ===
test -e /usr/sbin/ufw && echo UFW_PRESENT || echo UFW_ABSENT
'"""
_in, stdout, stderr = c.exec_command(cmd, timeout=40, get_pty=False)
print(stdout.read().decode("utf-8", "replace")[:9000])
err = stderr.read().decode("utf-8", "replace")
if err.strip() and "password" not in err.lower():
    print("[stderr]", err[:400])
c.close()

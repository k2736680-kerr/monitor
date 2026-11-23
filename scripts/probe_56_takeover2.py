"""只读：Apache 实际在服务什么、PostgreSQL 有没有连接、ComfyUI 是否适合面板托管。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.56", 22, "kerr", "kerr198", timeout=20,
          allow_agent=False, look_for_keys=False)
cmd = r"""echo kerr198 | sudo -S -p '' bash -c '
echo === pgadmin conf ===
cat /etc/apache2/conf-enabled/pgadmin4.conf
echo === apache log paths ===
ls -l /var/log/apache2/access.log /var/log/apache2/pgadmin*.log 2>/dev/null | head
echo === recent urls ===
awk "{print \$7}" /var/log/apache2/access.log 2>/dev/null | sed "s/?.*//" | awk "BEGIN{FS=\"/\"} {print \"/\"\$2}" | sort | uniq -c | sort -nr | head -15
echo === pg conns ===
sudo -u postgres psql -d agena -c "SELECT count(*) AS conns, count(*) FILTER (WHERE state='\''active'\'') AS active FROM pg_stat_activity WHERE datname='\''agena'\'';"
echo === pg roles ===
sudo -u postgres psql -c "\du"
echo === extensions ===
sudo -u postgres psql -d agena -c "SELECT extname, extversion FROM pg_extension;"
echo === disk free ===
df -h / /var/lib/postgresql /home/marko 2>/dev/null
echo === comfy cwd size ===
du -sh /home/marko/Apps/ComfyUI 2>/dev/null | head
echo === gpu ===
nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader
'"""
_in, stdout, stderr = c.exec_command(cmd, timeout=60, get_pty=False)
print(stdout.read().decode("utf-8", "replace")[:7000])
err = stderr.read().decode("utf-8", "replace")
if err.strip() and "password" not in err.lower():
    print("[stderr]", err[:500])
c.close()

"""只读：判断 56 上 Apache / PostgreSQL / ComfyUI 能否交给宝塔。不改配置、不重启。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.56", 22, "kerr", "kerr198", timeout=20,
          allow_agent=False, look_for_keys=False)
cmd = r"""echo kerr198 | sudo -S -p '' bash -c '
echo === apache vhost ===
cat /etc/apache2/sites-enabled/000-default.conf
echo === mods ===
ls /etc/apache2/mods-enabled
echo === docroot ===
find /var/www/html -maxdepth 2 -printf "%p %s\n" | head -40
echo === other conf ===
grep -RIn "DocumentRoot\|ProxyPass\|WSGIScriptAlias\|ServerName" /etc/apache2/sites-enabled /etc/apache2/conf-enabled 2>/dev/null | head -30
echo === pg dbs ===
sudo -u postgres psql -c "\l+" 
echo === pg sizes ===
sudo -u postgres psql -c "SELECT datname, pg_size_pretty(pg_database_size(datname)) FROM pg_database ORDER BY pg_database_size(datname) DESC;"
echo === listen ===
grep -n "^listen_addresses\|^port " /etc/postgresql/17/main/postgresql.conf
echo === supervisor ===
wc -l /etc/supervisor/conf.d/*.conf
grep -H "command=" /etc/supervisor/conf.d/*.conf
echo === bt own stacks ===
ls /www/server 2>/dev/null
'"""
_in, stdout, stderr = c.exec_command(cmd, timeout=40, get_pty=False)
print(stdout.read().decode("utf-8", "replace")[:8000])
err = stderr.read().decode("utf-8", "replace")
if err.strip() and "password" not in err.lower():
    print("[stderr]", err[:600])
c.close()

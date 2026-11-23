"""只改 56 上 /tmp/install_panel.sh 的两处：跳过已有 Web 的交互确认，防火墙函数直接返回。不执行安装。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.56", 22, "kerr", "kerr198", timeout=20,
          allow_agent=False, look_for_keys=False)

remote = r"""
python3 - << 'PY'
from pathlib import Path
p = Path("/tmp/install_panel.sh")
text = p.read_text(encoding="utf-8", errors="replace")
old_check = '''System_Check(){
	MYSQLD_CHECK=$(ps -ef |grep mysqld|grep -v grep|grep -v /www/server/mysql)
	PHP_CHECK=$(ps -ef|grep php-fpm|grep master|grep -v /www/server/php)
	NGINX_CHECK=$(ps -ef|grep nginx|grep master|grep -v /www/server/nginx)
	HTTPD_CHECK=$(ps -ef |grep -E 'httpd|apache'|grep -v /www/server/apache|grep -v grep)
	if [ "${PHP_CHECK}" ] || [ "${MYSQLD_CHECK}" ] || [ "${NGINX_CHECK}" ] || [ "${HTTPD_CHECK}" ];then
		Install_Check
	fi
}'''
new_check = '''System_Check(){
	echo "SKIP System_Check: existing apache/postgres left untouched"
	return 0
}'''
old_fw = '''Set_Firewall(){
	sshPort=$(cat /etc/ssh/sshd_config | grep 'Port '|awk '{print $2}')'''
new_fw = '''Set_Firewall(){
	echo "SKIP Set_Firewall: host firewall managed outside this installer"
	return 0
	sshPort=$(cat /etc/ssh/sshd_config | grep 'Port '|awk '{print $2}')'''
assert text.count(old_check) == 1, "System_Check block not unique"
assert text.count(old_fw) == 1, "Set_Firewall block not unique"
text = text.replace(old_check, new_check, 1).replace(old_fw, new_fw, 1)
p.write_text(text, encoding="utf-8")
print("PATCHED")
PY
grep -n "SKIP System_Check\|SKIP Set_Firewall" /tmp/install_panel.sh
"""
_in, stdout, stderr = c.exec_command(remote, timeout=30, get_pty=False)
print(stdout.read().decode())
err = stderr.read().decode()
if err.strip():
    print("[stderr]", err[:500])
print("[exit]", stdout.channel.recv_exit_status())
c.close()

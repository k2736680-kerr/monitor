"""只读勘察 10.0.10.200。不安装、不改配置、不重启。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.10.200", 22, "kerr", "moyoung0808", timeout=20,
          allow_agent=False, look_for_keys=False)

cmds = [
    ("id", "whoami; id; hostname; date; uptime"),
    ("os", "cat /etc/os-release | head -8; uname -a"),
    ("sudo", "echo moyoung0808 | sudo -S -p '' true && echo SUDO_OK || echo SUDO_FAIL"),
    ("bt", "ps -ef | grep -E 'BT-Panel|BT-Task' | grep -v grep || echo NO_BT; ls -ld /www/server/panel /etc/init.d/bt 2>&1 | head"),
    ("listen", "echo moyoung0808 | sudo -S -p '' ss -lntup"),
    ("units", "systemctl list-units --type=service --state=running --no-pager --no-legend"),
    ("docker", "docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}' 2>&1 | head -40"),
    ("fw", "echo moyoung0808 | sudo -S -p '' bash -c 'echo UFW=$(ufw status 2>&1 | head -1); echo CIS=$(systemctl is-active cis-iptables 2>&1); iptables -S INPUT 2>/dev/null | head -30'"),
    ("proxy", "grep -RIn --binary-files=without-match -E '7897|http_proxy|https_proxy' /etc/environment /etc/profile.d /etc/systemd/system 2>/dev/null | head -20 || echo NO_PROXY"),
    ("disk", "df -h / | tail -1; free -h | head -2"),
    ("web", "echo moyoung0808 | sudo -S -p '' bash -c 'dpkg -l | awk \"/^ii/ && \\$2 ~ /nginx|apache2|postgresql|mysql-server|docker-ce/ {print \\$2, \\$3}\" ; echo ===; ls /etc/nginx/sites-enabled /etc/apache2/sites-enabled 2>&1 | head'"),
]
for name, cmd in cmds:
    print("\n===== " + name + " =====")
    _in, stdout, stderr = c.exec_command(cmd, timeout=40, get_pty=False)
    out = stdout.read().decode("utf-8", "replace")
    err = stderr.read().decode("utf-8", "replace")
    print(out.rstrip()[:5000])
    if err.strip() and "password" not in err.lower() and "invalid escape" not in err.lower():
        print("[stderr]", err.rstrip()[:400])
    print("[exit]", stdout.channel.recv_exit_status())
c.close()

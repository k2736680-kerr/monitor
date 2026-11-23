"""只读勘察 10.0.30.56：系统、端口、宝塔、代理、docker。不安装、不改配置、不重启。"""
import paramiko

HOST = "10.0.30.56"
USER = "hadoop"
PASS = "hdfs@100.com"

CMDS = [
    ("whoami / host", "whoami; hostname; id; date; uptime"),
    ("os", "cat /etc/os-release 2>/dev/null | head -20; uname -a"),
    ("sudo", "echo 'hdfs@100.com' | sudo -S -p '' true && echo SUDO_OK || echo SUDO_FAIL"),
    ("bt process", "ps -ef | grep -E 'BT-Panel|BT-Task|btpanel' | grep -v grep || echo 'NO_BT_PROCESS'"),
    ("bt paths", "ls -ld /www/server/panel /etc/init.d/bt 2>&1 | head -20"),
    ("listen", "ss -lntup 2>/dev/null || netstat -lntup 2>/dev/null"),
    ("docker", "docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}' 2>&1 | head -80"),
    ("nginx/httpd units", "systemctl is-active docker nginx httpd apache2 bt mihomo 2>&1; systemctl list-units --type=service --state=running --no-pager 2>/dev/null | head -60"),
    ("proxy env files", "grep -RIn --binary-files=without-match -E '7897|http_proxy|https_proxy' /etc/environment /etc/profile /etc/profile.d /etc/systemd/system 2>/dev/null | head -40 || echo 'NO_PROXY_HITS'"),
    ("hosts bt", "grep -n bt.cn /etc/hosts || echo 'NO_BT_HOSTS'"),
    ("disk mem", "df -h / /www 2>/dev/null; free -h"),
    ("firewall", "systemctl is-active firewalld ufw 2>&1; sudo -n true 2>/dev/null; echo 'hdfs@100.com' | sudo -S -p '' bash -c 'iptables -S 2>/dev/null | head -5; echo ---; nft list ruleset 2>/dev/null | head -5' "),
]


def main():
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, port=22, username=USER, password=PASS, timeout=20,
              allow_agent=False, look_for_keys=False)
    for name, cmd in CMDS:
        print("\n===== " + name + " =====")
        stdin, stdout, stderr = c.exec_command(cmd, timeout=40, get_pty=False)
        out = stdout.read().decode("utf-8", "replace")
        err = stderr.read().decode("utf-8", "replace")
        code = stdout.channel.recv_exit_status()
        print(out.rstrip())
        if err.strip():
            print("[stderr] " + err.rstrip()[:800])
        print("[exit] " + str(code))
    c.close()


if __name__ == "__main__":
    main()

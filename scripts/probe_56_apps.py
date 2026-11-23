"""只读：确认 56 上 8188/8189 归属、Apache 站点，并下载安装脚本只看防火墙段落，不执行安装。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.56", 22, "kerr", "kerr198", timeout=20,
          allow_agent=False, look_for_keys=False)

cmds = [
    ("py", r"""echo kerr198 | sudo -S -p '' bash -c 'tr "\0" " " < /proc/18471/cmdline; echo; tr "\0" " " < /proc/65248/cmdline; echo; ls -l /proc/18471/cwd /proc/65248/cwd'"""),
    ("sup", "echo kerr198 | sudo -S -p '' supervisorctl status"),
    ("apache", "echo kerr198 | sudo -S -p '' bash -c 'apache2ctl -S 2>&1 | head -30; echo ===; ls /etc/apache2/sites-enabled'"),
    ("pkg", "dpkg -l | awk '/^ii/ && $2 ~ /nginx|apache2|postgresql/ {print $2,$3}'"),
    ("download", "curl -fsSL --max-time 25 -o /tmp/install_panel.sh -w 'http:%{http_code} size:%{size_download}\\n' https://download.bt.cn/install/install_panel.sh; wc -l /tmp/install_panel.sh"),
]
for name, cmd in cmds:
    print("\n===== " + name + " =====")
    _in, stdout, stderr = c.exec_command(cmd, timeout=40, get_pty=False)
    out = stdout.read().decode("utf-8", "replace")
    err = stderr.read().decode("utf-8", "replace")
    print(out.rstrip()[:4000])
    if err.strip() and "password" not in err.lower():
        print("[stderr]", err.rstrip()[:400])
    print("[exit]", stdout.channel.recv_exit_status())

# pull the installer locally for inspection; do not execute it
sftp = c.open_sftp()
sftp.get("/tmp/install_panel.sh", r"D:\AutoTestTools\Projects\监控\scripts\_install_panel_56.sh")
sftp.close()
c.close()
print("SAVED installer")

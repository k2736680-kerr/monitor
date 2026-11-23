"""在 10.0.30.56 安装宝塔面板。

约束：
- 不清代理变量以外的环境；安装进程显式 unset 代理。
- 不传会改防火墙的参数；本机无 ufw，Set_Firewall 会空跑。
- 端口固定 8888（已确认空闲），不碰 80/443/5432/8188/8189。
- 安装前后记录 apache2 / postgresql / comfyui 状态。
"""
import paramiko
import time

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.56", 22, "kerr", "kerr198", timeout=20,
          allow_agent=False, look_for_keys=False)

pre = r"""echo kerr198 | sudo -S -p '' bash -c '
echo PRE_APACHE=$(systemctl is-active apache2)
echo PRE_PG=$(systemctl is-active postgresql@17-main)
echo PRE_COMFY=$(supervisorctl status | tr "\n" ";")
echo PRE_UFW=$(test -e /usr/sbin/ufw && echo PRESENT || echo ABSENT)
echo PRE_8888=$(ss -lnt | awk "\$4 ~ /:8888$/ {print \$4}")
'"""
_in, stdout, stderr = c.exec_command(pre, timeout=30, get_pty=False)
print(stdout.read().decode())
pre_err = stderr.read().decode()
if pre_err.strip() and "password" not in pre_err.lower():
    print("[pre stderr]", pre_err[:300])

install = r"""echo kerr198 | sudo -S -p '' bash -c '
set -o pipefail
env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY -u all_proxy \
  bash /tmp/install_panel.sh -y --ssl-disable
'"""
transport = c.get_transport()
chan = transport.open_session()
chan.settimeout(30)
chan.exec_command(install)
chan.settimeout(None)

deadline = time.time() + 1500
buf = ""
while True:
    if chan.recv_ready():
        data = chan.recv(4096).decode("utf-8", "replace")
        buf += data
        print(data, end="", flush=True)
    if chan.recv_stderr_ready():
        err = chan.recv_stderr(4096).decode("utf-8", "replace")
        if err.strip() and "password" not in err.lower():
            print("[stderr] " + err, end="", flush=True)
    if chan.exit_status_ready() and not chan.recv_ready():
        break
    if time.time() > deadline:
        print("\nTIMEOUT waiting for installer")
        break
    if not chan.recv_ready() and not chan.exit_status_ready():
        time.sleep(2)

code = chan.recv_exit_status()
print("\nINSTALL_EXIT", code)

post = r"""echo kerr198 | sudo -S -p '' bash -c '
echo POST_APACHE=$(systemctl is-active apache2)
echo POST_PG=$(systemctl is-active postgresql@17-main)
echo POST_COMFY=$(supervisorctl status | tr "\n" ";")
echo POST_BT=$(ps -ef | grep -E "BT-Panel" | grep -v grep | wc -l)
echo POST_PORT=$(cat /www/server/panel/data/port.pl 2>/dev/null)
echo POST_UFW=$(test -e /usr/sbin/ufw && echo PRESENT || echo ABSENT)
echo POST_INPUT=$(iptables -S INPUT | head -20)
'"""
_in, stdout, stderr = c.exec_command(post, timeout=30, get_pty=False)
print(stdout.read().decode())
c.close()

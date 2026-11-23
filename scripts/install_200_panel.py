"""在 10.0.10.200 安装面板。使用已打补丁的脚本，不改防火墙、不重启容器。"""
import paramiko
import time

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.10.200", 22, "kerr", "moyoung0808", timeout=20,
          allow_agent=False, look_for_keys=False)

def snap(label):
    cmd = r"""echo moyoung0808 | sudo -S -p '' bash -c '
echo %s_DOCKER=$(docker ps -q | wc -l)
echo %s_UFW=$(ufw status | head -1)
echo %s_INPUT=$(iptables -S INPUT | head -3 | tr "\n" ";")
echo %s_PG=$(systemctl is-active postgresql@16-main)
echo %s_SEA=$(docker inspect -f "{{.State.Status}}" seafile-caddy)
'""" % (label, label, label, label, label)
    _in, stdout, stderr = c.exec_command(cmd, timeout=30, get_pty=False)
    print(stdout.read().decode("utf-8", "replace"))

snap("PRE")

install = r"""echo moyoung0808 | sudo -S -p '' bash -c '
env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY -u all_proxy \
  bash /tmp/install_panel_200.sh -y --port 39044 --ssl-disable
'"""
chan = c.get_transport().open_session()
chan.settimeout(30)
chan.exec_command(install)
chan.settimeout(None)
deadline = time.time() + 1500
while True:
    if chan.recv_ready():
        print(chan.recv(4096).decode("utf-8", "replace"), end="", flush=True)
    if chan.recv_stderr_ready():
        err = chan.recv_stderr(4096).decode("utf-8", "replace")
        if err.strip() and "password" not in err.lower():
            print("[stderr] " + err, end="", flush=True)
    if chan.exit_status_ready() and not chan.recv_ready():
        break
    if time.time() > deadline:
        print("\nTIMEOUT")
        break
    if not chan.recv_ready() and not chan.exit_status_ready():
        time.sleep(2)
print("\nINSTALL_EXIT", chan.recv_exit_status())
snap("POST")
c.close()

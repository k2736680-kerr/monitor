"""把 56 的防火墙从 cis-iptables 切到 ufw。先写放行再启用，启用后另开一条 SSH 验证。"""
import paramiko

HOST, USER, PASS = "10.0.30.56", "kerr", "kerr198"


def run(cmd, timeout=60):
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, 22, USER, PASS, timeout=20, allow_agent=False, look_for_keys=False)
    _in, stdout, stderr = c.exec_command(cmd, timeout=timeout, get_pty=False)
    out = stdout.read().decode("utf-8", "replace")
    err = stderr.read().decode("utf-8", "replace")
    code = stdout.channel.recv_exit_status()
    c.close()
    return code, out, err


switch = r"""echo kerr198 | sudo -S -p '' bash -c '
set -e
iptables-save > /root/iptables.before-ufw.20261104
cp -a /etc/ufw/ufw.conf /etc/ufw/ufw.conf.bak.20261104
ufw --force reset
ufw default deny incoming
ufw default allow outgoing
ufw allow from 10.0.0.0/8 to any port 22 proto tcp comment "ssh-lan"
ufw allow from 10.0.0.0/8 to any port 8188 proto tcp comment "comfyui-0"
ufw allow from 10.0.0.0/8 to any port 8189 proto tcp comment "comfyui-1"
ufw allow from 10.0.0.0/8 to any port 37078 proto tcp comment "bt-panel"
systemctl disable --now cis-iptables.service
ufw --force enable
echo === status ===
ufw status verbose
echo === cis ===
systemctl is-enabled cis-iptables || true
systemctl is-active cis-iptables || true
'"""
code, out, err = run(switch, timeout=90)
print(out)
if err.strip() and "password" not in err.lower():
    print("[stderr]", err[:800])
print("[exit]", code)

code, out, err = run("echo NEW_SSH_OK; supervisorctl status; ss -lnt | awk '$4 ~ /:(22|8188|8189|37078)$/'", timeout=30)
print("=== second session ===")
print(out)
if err.strip():
    print("[stderr]", err[:300])
print("[exit]", code)

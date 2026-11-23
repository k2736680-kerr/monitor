"""按宝塔官方脚本只装 Docker。安装前记下 ComfyUI pid，装完核对未变。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.56", 22, "kerr", "kerr198", timeout=20,
          allow_agent=False, look_for_keys=False)
cmd = r"""echo kerr198 | sudo -S -p '' bash -c '
set -e
echo === comfy before ===
supervisorctl status
cd /tmp
curl -fsSL --max-time 60 -o docker_install.sh https://download.bt.cn/install/0/docker_install.sh
wc -l docker_install.sh
env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY -u all_proxy \
  bash docker_install.sh install
echo === docker ===
docker --version
systemctl is-active docker
docker info --format "Server={{.ServerVersion}} Runtime={{.DefaultRuntime}}"
echo === comfy after ===
supervisorctl status
'"""
_in, stdout, stderr = c.exec_command(cmd, timeout=900, get_pty=False)
print(stdout.read().decode("utf-8", "replace")[-8000:])
err = stderr.read().decode("utf-8", "replace")
if err.strip() and "password" not in err.lower():
    print("[stderr tail]", err[-800:])
print("[exit]", stdout.channel.recv_exit_status())
c.close()

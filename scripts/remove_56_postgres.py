"""停用并卸载 PostgreSQL 17，删除数据目录。先确认没有外部连接，并核对 NVIDIA 驱动仍在。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.56", 22, "kerr", "kerr198", timeout=20,
          allow_agent=False, look_for_keys=False)
cmd = r"""echo kerr198 | sudo -S -p '' bash -c '
set -e
echo === nvidia ===
nvidia-smi --query-gpu=index,driver_version,memory.used --format=csv,noheader
dpkg -l | awk "/^ii/ && \$2 ~ /nvidia-driver|nvidia-utils|nvidia-firmware/ {print \$2, \$3}"
echo === pg clients ===
sudo -u postgres psql -d agena -c "SELECT pid, usename, client_addr, application_name FROM pg_stat_activity WHERE datname='\''agena'\'' AND pid <> pg_backend_pid();"
echo === comfy before ===
supervisorctl status
export DEBIAN_FRONTEND=noninteractive
systemctl disable --now postgresql
apt-get purge -y postgresql-17 postgresql-client-17 postgresql-client-common postgresql-common
if [ -d /var/lib/postgresql ]; then
  rm -rf /var/lib/postgresql
fi
echo === left pkg ===
dpkg -l | awk "/^ii/ && \$2 ~ /postgres/ {print \$2}" || true
echo === data ===
ls /var/lib/postgresql 2>&1 | head
echo === port 5432 ===
ss -lnt | awk "\$4 ~ /:5432\$/" || echo PORT5432_FREE
echo === comfy after ===
supervisorctl status
'"""
_in, stdout, stderr = c.exec_command(cmd, timeout=300, get_pty=False)
print(stdout.read().decode("utf-8", "replace")[-7000:])
err = stderr.read().decode("utf-8", "replace")
if err.strip() and "password" not in err.lower():
    print("[stderr tail]", err[-600:])
print("[exit]", stdout.channel.recv_exit_status())
c.close()

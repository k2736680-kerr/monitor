"""只读：56 上有没有 ufw，以及默认端口 8888 是否空闲。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.56", 22, "kerr", "kerr198", timeout=20,
          allow_agent=False, look_for_keys=False)
cmd = r"""
echo kerr198 | sudo -S -p '' bash -c '
echo -n UFW_BIN=; ls -l /usr/sbin/ufw 2>&1 | head -1
echo -n UFW_STATUS=; ufw status 2>&1 | head -3
echo -n PORT_8888=; ss -lnt | awk "\$4 ~ /:8888\$/ {print}" || true
echo -n PORT_888=; ss -lnt | awk "\$4 ~ /:888\$/ {print}" || true
echo -n PORT_20_21=; ss -lnt | awk "\$4 ~ /:(20|21)\$/ {print}" || true
dpkg -l ufw 2>/dev/null | awk "/^ii/{print}"
'
"""
_in, stdout, stderr = c.exec_command(cmd, timeout=30, get_pty=False)
print(stdout.read().decode("utf-8", "replace"))
err = stderr.read().decode("utf-8", "replace")
if err.strip() and "password" not in err.lower():
    print("[stderr]", err[:400])
c.close()

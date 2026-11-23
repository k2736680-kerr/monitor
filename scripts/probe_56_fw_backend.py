"""只读：iptables 后端、当前 SSH 来源、apache/pg 包名、ComfyUI pid。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.56", 22, "kerr", "kerr198", timeout=20,
          allow_agent=False, look_for_keys=False)
cmd = r"""echo kerr198 | sudo -S -p '' bash -c '
echo === iptables version ===
iptables --version
update-alternatives --display iptables 2>&1 | head -15
echo === nft ===
nft list ruleset 2>&1 | head -20
echo === ssh peers ===
ss -tnp | awk "/:22 /"
echo === ufw conf ===
grep -E "^ENABLED|^IPV6" /etc/ufw/ufw.conf
echo === comfy ===
supervisorctl status
echo === pkgs ===
dpkg -l | awk "/^ii/ && \$2 ~ /apache2|pgadmin|postgresql|wsgi/ {print \$2, \$3}"
echo === pg data ===
du -sh /var/lib/postgresql 2>/dev/null
echo === docker ===
command -v docker || echo NO_DOCKER
'"""
_in, stdout, stderr = c.exec_command(cmd, timeout=40, get_pty=False)
print(stdout.read().decode("utf-8", "replace")[:7000])
err = stderr.read().decode("utf-8", "replace")
if err.strip() and "password" not in err.lower():
    print("[stderr]", err[:400])
c.close()

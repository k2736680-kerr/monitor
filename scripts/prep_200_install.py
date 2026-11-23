"""给 200 准备安装脚本：跳过已有环境确认、防火墙和内核参数改动。先找一个空闲端口。不安装。"""
import paramiko
from pathlib import Path

src = Path(r"D:\AutoTestTools\Projects\监控\scripts\_install_panel_56.sh").read_text(encoding="utf-8")
src = src.replace("\r\n", "\n")
# 本地这份是改动前的原文，按函数头打补丁。
replacements = [
    ("System_Check(){\n\tMYSQLD_CHECK=$(ps -ef |grep mysqld|grep -v grep|grep -v /www/server/mysql)",
     "System_Check(){\n\techo \"SKIP System_Check\"\n\treturn 0\n\tMYSQLD_CHECK=$(ps -ef |grep mysqld|grep -v grep|grep -v /www/server/mysql)"),
    ("Set_Firewall(){\n\tsshPort=$(cat /etc/ssh/sshd_config | grep 'Port '|awk '{print $2}')",
     "Set_Firewall(){\n\techo \"SKIP Set_Firewall\"\n\treturn 0\n\tsshPort=$(cat /etc/ssh/sshd_config | grep 'Port '|awk '{print $2}')"),
    ("Apply_MPTCP_Hardening(){\n    [ -e /proc/sys/net/mptcp/enabled ] || return 0",
     "Apply_MPTCP_Hardening(){\n    echo \"SKIP MPTCP\"\n    return 0\n    [ -e /proc/sys/net/mptcp/enabled ] || return 0"),
]
for old, new in replacements:
    assert src.count(old) == 1, old[:40]
    src = src.replace(old, new, 1)
out = Path(r"D:\AutoTestTools\Projects\监控\scripts\_install_panel_200.sh")
out.write_text(src, encoding="utf-8", newline="\n")

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.10.200", 22, "kerr", "moyoung0808", timeout=20,
          allow_agent=False, look_for_keys=False)
sftp = c.open_sftp()
sftp.put(str(out), "/tmp/install_panel_200.sh")
sftp.close()
cmd = r"""echo moyoung0808 | sudo -S -p '' bash -c '
for p in 39044 20999 18089 27999 39045; do
  if ! ss -lnt | awk "{print \$4}" | grep -q ":$p$"; then echo FREE $p; break; fi
done
echo === markers ===
grep -c "SKIP System_Check\|SKIP Set_Firewall\|SKIP MPTCP" /tmp/install_panel_200.sh
echo === ufw now ===
ufw status | head -1
echo === docker count ===
docker ps -q | wc -l
'"""
_in, stdout, stderr = c.exec_command(cmd, timeout=30, get_pty=False)
print(stdout.read().decode("utf-8", "replace"))
err = stderr.read().decode("utf-8", "replace")
if err.strip() and "password" not in err.lower():
    print("[stderr]", err[:300])
c.close()

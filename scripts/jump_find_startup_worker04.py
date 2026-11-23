"""
只读取证：worker-04（10.0.30.54）node_exporter / ray 的原始启动方式。
跳板 155 -> 54，hadoop/hdfs@100.com。仅读取，不改任何东西。
"""
import paramiko

BASTION = "10.0.30.155"
TARGET = "10.0.30.54"
USER = "hadoop"
PASS = "hdfs@100.com"


def connect(host, sock=None):
    cli = paramiko.SSHClient()
    cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    cli.connect(host, port=22, username=USER, password=PASS, timeout=25,
               allow_agent=False, look_for_keys=False, sock=sock)
    return cli


def run(cli, cmd, timeout=120):
    stdin, stdout, stderr = cli.exec_command(cmd, timeout=timeout, get_pty=False)
    out = stdout.read().decode("utf-8", "replace")
    err = stderr.read().decode("utf-8", "replace")
    code = stdout.channel.recv_exit_status()
    return code, out, err


b = connect(BASTION)
trans = b.get_transport()
chan = trans.open_channel("direct-tcpip", (TARGET, 22), ("", 0))
t = connect(TARGET, sock=chan)

cmds = [
    ("docker ps -a (all)", "docker ps -a --format 'table {{.Names}}\\t{{.Image}}\\t{{.Status}}' 2>&1 | head -40"),
    ("docker images", "docker images 2>&1 | grep -iE 'exporter|ray|prom' || echo 'no matching images'"),
    ("supervisorctl status", "supervisorctl status 2>&1 | head -40 || echo 'NO SUPERVISOR'"),
    ("node_exporter binary locations", "ls -la /usr/local/bin/node_exporter /usr/bin/node_exporter /usr/sbin/node_exporter 2>&1; which node_exporter 2>&1"),
    ("ray binary", "which ray 2>&1; ls -la /usr/local/bin/ray 2>&1"),
    ("bash_history node/ray", "grep -iE 'node_exporter|ray start|raylet|--web.listen-address|9100|18082' ~/.bash_history 2>/dev/null | tail -30 || echo 'no history'"),
    ("crontab -l", "crontab -l 2>&1 || echo 'no crontab'"),
    ("systemd unit files", "systemctl list-unit-files 2>/dev/null | grep -iE 'node|exporter|ray|prometheus' || echo 'no unit files'"),
    ("/etc/systemd drop-ins", "ls -la /etc/systemd/system/ 2>/dev/null | grep -iE 'node|ray|exporter' || echo 'none'"),
    ("running ray (broad)", "ps -eo pid,user,comm,args 2>/dev/null | grep -iE 'ray|dashboard|exporter' | grep -v grep | head || echo 'NONE'"),
    ("listening full (recheck)", "ss -ltnp 2>/dev/null | grep -E ':(9100|18082|8080|8123)' || echo 'check'"),
]
for name, cmd in cmds:
    print("\n=== %s ===" % name)
    c, o, e = run(t, cmd)
    print("exit=%s" % c)
    print(o.strip() if o.strip() else (e.strip() if e.strip() else "(empty)"))

try:
    t.close()
except Exception:
    pass
try:
    b.close()
except Exception:
    pass
print("\n== DONE (read-only) ==")

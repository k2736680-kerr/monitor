"""
只读取证：worker-04 上 node-exporter / worker-04 容器日志尾部，评估 docker start 风险。跳板 155->54。仅读。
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
    ("node-exporter logs (tail 15)", "docker logs --tail 15 node-exporter 2>&1"),
    ("worker-04 logs (tail 40)", "docker logs --tail 40 worker-04 2>&1"),
    ("docker daemon enabled?", "systemctl is-enabled docker 2>&1; systemctl is-active docker 2>&1"),
    ("why worker-04 exited (inspect State)", "docker inspect worker-04 --format 'ExitCode={{.State.ExitCode}} Error={{.State.Error}} FinishedAt={{.State.FinishedAt}} StartedAt={{.State.StartedAt}} RestartCount={{.RestartCount}}' 2>&1"),
    ("ray head address in worker-04 env?", "docker inspect worker-04 --format '{{range .Config.Env}}{{.}}\\n{{end}}' 2>&1 | grep -iE 'ray|redis|head|gcs' || echo 'no ray env'"),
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

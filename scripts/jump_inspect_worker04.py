"""
只读取证：worker-04 上相关 docker 容器的端口映射与重启策略。跳板 155->54。仅读。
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
    ("node-exporter inspect (ports/restart)", "docker inspect node-exporter --format 'Ports={{.NetworkSettings.Ports}} Restart={{.HostConfig.RestartPolicy.Name}} Cmd={{.Config.Cmd}}' 2>&1"),
    ("worker-04 container inspect (ray)", "docker inspect worker-04 --format 'Ports={{.NetworkSettings.Ports}} Restart={{.HostConfig.RestartPolicy.Name}} Image={{.Config.Image}}' 2>&1"),
    ("alcor-local-registry ports", "docker inspect alcor-local-registry --format 'Ports={{.NetworkSettings.Ports}} Restart={{.HostConfig.RestartPolicy.Name}}' 2>&1"),
    ("jenkins-agent ports", "docker inspect jenkins-agent --format 'Ports={{.NetworkSettings.Ports}} Restart={{.HostConfig.RestartPolicy.Name}}' 2>&1"),
    ("docker compose projects?", "ls -la /opt/*/docker-compose.yml /home/*/docker-compose.yml /data/*/docker-compose.yml 2>/dev/null; ls /etc/docker/compose* 2>/dev/null || echo 'no compose files found in common paths'"),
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

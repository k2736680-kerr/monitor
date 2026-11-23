"""
跳板机只读诊断 worker-04（10.0.30.54）
访问方式：先 SSH 10.0.30.155（跳板机），再用 direct-tcpip 隧道登 10.0.30.54
账号统一 hadoop / hdfs@100.com（铁律：01~05 禁止直连，必须走 155 跳板）

用法：
  只读模式（默认）：python jump_diag_worker04.py
  （可加 --fix 进入受控修复，但需大人单独授权）

依赖：paramiko
"""
import paramiko
import sys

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


def main():
    print("== STEP1: connect bastion %s ==" % BASTION)
    b = connect(BASTION)
    c, o, e = run(b, "hostname; id -un")
    print("bastion:", o.strip().splitlines()[0], "/", o.strip().splitlines()[1] if len(o.strip().splitlines()) > 1 else "")

    print("\n== STEP2: tunnel via bastion -> %s:22 ==" % TARGET)
    trans = b.get_transport()
    chan = trans.open_channel("direct-tcpip", (TARGET, 22), ("", 0))
    t = connect(TARGET, sock=chan)
    c, o, e = run(t, "hostname; uname -n")
    print("TARGET:", o.strip().splitlines()[0], "/", o.strip().splitlines()[1] if len(o.strip().splitlines()) > 1 else "")

    print("\n== STEP3: read-only diagnostics on worker-04 ==")
    cmds = [
        ("uptime/reboot", "uptime; who -b 2>/dev/null"),
        ("node_exporter process", "ps -eo pid,comm,args | grep -E 'node_exporter' | grep -v grep || echo 'NO node_exporter PROCESS'"),
        ("ray process", "ps -eo pid,comm,args | grep -iE 'ray|dashboard_agent|raylet' | grep -v grep | head -20 || echo 'NO RAY PROCESS'"),
        ("ports 9100/18082", "ss -ltn 2>/dev/null | grep -E ':(9100|18082)' || echo 'PORTS 9100/18082 NOT LISTENING'"),
        ("systemd node_exporter", "systemctl is-active node_exporter 2>&1; systemctl is-enabled node_exporter 2>&1"),
        ("sudo probe", "echo '%s' | sudo -S -p '' true 2>&1 && echo SUDO_OK || echo SUDO_FAIL" % PASS),
        ("docker ps -a", "docker ps -a --format 'table {{.Names}}\\t{{.Image}}\\t{{.Status}}\\t{{.Ports}}' 2>&1 | head -40"),
        ("supervisorctl", "supervisorctl status 2>&1 | head -30 || echo 'no supervisor'"),
        ("history grep", "grep -iE 'node_exporter|ray start|--metrics' ~/.bash_history 2>/dev/null | tail -20 || echo 'no history'"),
        ("crontab", "crontab -l 2>&1 || echo 'no crontab'"),
    ]
    for name, cmd in cmds:
        print("\n--- %s ---" % name)
        c, o, e = run(t, cmd)
        print("exit=%s" % c)
        print(o.strip() if o.strip() else (e.strip() if e.strip() else "(empty)"))

    print("\n== DONE ==")
    try:
        t.close()
    except Exception:
        pass
    try:
        b.close()
    except Exception:
        pass


if __name__ == "__main__":
    main()

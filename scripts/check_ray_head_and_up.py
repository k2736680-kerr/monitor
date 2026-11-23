"""只读：在跳板机 155 上确认 ray GCS(6379) 是否存活 + 当前 worker-04 的 up 状态。"""
import paramiko, urllib.request, json, socket

BASTION = "10.0.30.155"
USER = "hadoop"
PASS = "hdfs@100.com"

def connect(host, sock=None):
    cli = paramiko.SSHClient()
    cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    cli.connect(host, port=22, username=USER, password=PASS, timeout=25,
               allow_agent=False, look_for_keys=False, sock=sock)
    return cli

def run(cli, cmd, timeout=60):
    stdin, stdout, stderr = cli.exec_command(cmd, timeout=timeout, get_pty=False)
    out = stdout.read().decode("utf-8", "replace")
    err = stderr.read().decode("utf-8", "replace")
    code = stdout.channel.recv_exit_status()
    return code, out, err

b = connect(BASTION)
print("=== bastion 155: is ray GCS 6379 listening? ===")
c, o, e = run(b, "ss -ltn 2>/dev/null | grep -E ':(6379|8080|8265)' || echo 'NOT LISTENING'")
print(o.strip() if o.strip() else e.strip())

print("\n=== ray head container? ===")
c, o, e = run(b, "docker ps --format 'table {{.Names}}\\t{{.Image}}\\t{{.Status}}' 2>/dev/null | grep -iE 'ray|gcs|head' || echo 'no ray container running on 155'")
print(o.strip() if o.strip() else e.strip())

print("\n=== current Prometheus up for worker-04 (via 155:9090) ===")
try:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request("http://127.0.0.1:9090/api/v1/query?query=up{instance=%22worker-04%22}")
    d = json.loads(opener.open(req, timeout=10).read().decode())
    for r in d["data"]["result"]:
        print(r["metric"].get("job"), "=", r["value"][1])
except Exception as ex:
    print("ERR", repr(ex))

try:
    b.close()
except Exception:
    pass
print("\n== DONE (read-only) ==")

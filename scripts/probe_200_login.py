"""只读试登 10.0.10.200。失败即停，不安装、不改配置。"""
import paramiko
import socket

HOST = "10.0.10.200"
socket.setdefaulttimeout(8)
try:
    s = socket.create_connection((HOST, 22), 8)
    banner = s.recv(128).decode("utf-8", "replace").strip()
    s.close()
    print("PORT22", banner)
except Exception as e:
    print("PORT22_FAIL", type(e).__name__, e)
    raise SystemExit(0)

for user, password in (("kerr", "kerr198"), ("hadoop", "hdfs@100.com")):
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        c.connect(HOST, 22, user, password, timeout=12, allow_agent=False, look_for_keys=False)
    except Exception as e:
        print(user, "FAIL", type(e).__name__)
        continue
    _in, stdout, stderr = c.exec_command("whoami; hostname; . /etc/os-release; echo $PRETTY_NAME", timeout=20, get_pty=False)
    print(user, "OK", stdout.read().decode("utf-8", "replace").strip())
    c.close()
    break

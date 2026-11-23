"""只读：从 155 用 hadoop 免密试探 10.0.30.56 是否通，不通则只在 155 上看连通性。不改配置。"""
import paramiko

BASTION = "10.0.30.155"
USER = "hadoop"
PASS = "hdfs@100.com"
TARGET = "10.0.30.56"

PROBE = r"""
echo '=== whoami on 155 ==='
whoami; hostname
echo '=== key ==='
ls -l ~/.ssh/id_ed25519 ~/.ssh/id_rsa 2>&1 | head
echo '=== tcp 22 ==='
timeout 5 bash -c 'echo >/dev/tcp/10.0.30.56/22' && echo PORT22_OPEN || echo PORT22_CLOSED
echo '=== ssh BatchMode ==='
ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new -o ConnectTimeout=8 hadoop@10.0.30.56 'echo SSH_OK; hostname; whoami' 2>&1 | head -20
"""


def main():
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(BASTION, port=22, username=USER, password=PASS, timeout=20,
              allow_agent=False, look_for_keys=False)
    stdin, stdout, stderr = c.exec_command(PROBE, timeout=40, get_pty=False)
    print(stdout.read().decode("utf-8", "replace"))
    err = stderr.read().decode("utf-8", "replace")
    if err.strip():
        print("[stderr]", err[:1000])
    print("[exit]", stdout.channel.recv_exit_status())
    c.close()


if __name__ == "__main__":
    main()

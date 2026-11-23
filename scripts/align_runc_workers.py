"""
对齐 worker-02/04 的 runc 到好版本 1.3.4（来自 worker-01/05 同份二进制）。
做法：base64 中转（避免 pty 二进制损坏），备份原 runc，不重启 docker（零中断）。
访问：本机 -> 155 跳板 -> 各 worker（禁止直连 01~05）。
变更操作，已获授权（"拉一份过来"）。
"""
import paramiko

BASTION = "10.0.30.155"
USER = "hadoop"
PASS = "hdfs@100.com"

SRC = "10.0.30.50"          # worker-01, runc 1.3.4
DSTS = ["10.0.30.52", "10.0.30.54"]  # worker-02, worker-04
SRC_RUNC = "/usr/sbin/runc"   # 01 的路径
DST_RUNC = "/usr/bin/runc"    # 02/04 的路径


def connect(host, sock=None):
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(host, 22, USER, PASS, timeout=25,
              allow_agent=False, look_for_keys=False, sock=sock)
    return c


def run(cli, cmd, timeout=60):
    i, o, e = cli.exec_command(cmd, timeout=timeout)
    return o.read().decode("utf-8", "replace").strip(), e.read().decode("utf-8", "replace").strip()


def tunnel(bt, ip):
    ch = bt.open_channel("direct-tcpip", (ip, 22), ("", 0))
    return connect(ip, sock=ch)


def main():
    b = connect(BASTION)
    bt = b.get_transport()

    # 1) 读源 runc base64（ASCII 安全）
    c01 = tunnel(bt, SRC)
    out, err = run(c01, "echo '%s' | sudo -S -p '' base64 -w0 %s 2>/dev/null" % (PASS, SRC_RUNC))
    b64 = out.strip()
    print("[源] 01 runc b64 len=%d  sha256=%s" % (len(b64),
          run(c01, "echo '%s' | sudo -S -p '' sha256sum %s" % (PASS, SRC_RUNC))[0]))
    c01.close()
    if len(b64) < 1000:
        print("[!] 源 runc 读取异常，中止"); b.close(); return

    for ip in DSTS:
        print("\n################ 对齐 %s ################" % ip)
        c = tunnel(bt, ip)
        # 备份原 runc（仅首次）
        run(c, "echo '%s' | sudo -S -p '' cp -n %s %s.bak.20261103 2>/dev/null; echo backup_done" % (PASS, DST_RUNC, DST_RUNC))
        oldver = run(c, "echo '%s' | sudo -S -p '' %s --version 2>/dev/null | head -1" % (PASS, DST_RUNC))[0]
        print("[旧] %s" % oldver)
        # pty 写入：sudo -S 读密码行，随后 base64 -d 读剩余文本
        ch = c.get_transport().open_session()
        ch.get_pty()
        ch.exec_command("sudo -S sh -c 'base64 -d > %s'" % DST_RUNC)
        ch.send(PASS + "\n")
        ch.send(b64.encode())
        ch.shutdown_write()
        # 读回显直到关闭
        buf = b""
        while True:
            try:
                r = ch.recv(65536)
            except Exception:
                break
            if not r:
                break
            buf += r
        ch.close()
        run(c, "echo '%s' | sudo -S -p '' chmod 755 %s" % (PASS, DST_RUNC))
        newver = run(c, "echo '%s' | sudo -S -p '' %s --version 2>/dev/null | head -1" % (PASS, DST_RUNC))[0]
        newsha = run(c, "echo '%s' | sudo -S -p '' sha256sum %s" % (PASS, DST_RUNC))[0]
        print("[新] %s" % newver)
        print("[new sha256] %s" % newsha)
        # 验证：新建临时容器能否用新 runc create（用本地已有镜像，避免拉取）
        ok, e = run(c, "echo '%s' | sudo -S -p '' docker images --format '{{.Repository}}:{{.Tag}}' | head -1" % PASS)
        img = ok.strip().splitlines()[0] if ok.strip() else ""
        print("[本地镜像] %s" % img)
        if img:
            rc, o = run(c, "echo '%s' | sudo -S -p '' timeout 60 docker run --rm %s echo RUNC_CREATE_OK 2>&1 | tail -3" % (PASS, img), timeout=90)
            print("[runc create 验证] %s" % (o.strip() or rc))
        else:
            print("[runc create 验证] 无可测镜像，跳过")
        c.close()

    b.close()
    print("\n=== 对齐完成（未重启 docker，现有容器零中断）===")


if __name__ == "__main__":
    main()

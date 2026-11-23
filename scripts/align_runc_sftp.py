"""
可靠对齐 worker-02/04 的 runc 到好版本 1.3.4（来自 worker-01）。
传输方式：paramiko SFTP 经 direct-tcpip 隧道，二进制流（不经过 pty，不靠 base64）。
步骤：① 从 01 SFTP 下载 runc 到本机内存/临时文件 -> ② 备份 02/04 原 runc（仅原本有内容时）-> ③ SFTP 上传到 02/04。
不重启 docker，零中断；修复 02 的损坏 runc 优先。
访问：本机 -> 155 跳板 -> 各 worker。
"""
import paramiko, io, os

BASTION = "10.0.30.155"
USER = "hadoop"
PASS = "hdfs@100.com"
SRC = "10.0.30.50"            # worker-01
DSTS = ["10.0.30.52", "10.0.30.54"]  # worker-02, worker-04
SRC_RUNC = "/usr/sbin/runc"   # 01 路径（1.3.4）
DST_RUNC = "/usr/bin/runc"    # 02/04 路径（1.1.12 / 损坏）


def conn(host, sock=None):
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(host, 22, USER, PASS, timeout=25,
              allow_agent=False, look_for_keys=False, sock=sock)
    return c


def run(cli, cmd, t=30):
    i, o, e = cli.exec_command(cmd, timeout=t)
    return o.read().decode("utf-8", "replace").strip() or e.read().decode("utf-8", "replace").strip()


def tunnel(bt, ip):
    ch = bt.open_channel("direct-tcpip", (ip, 22), ("", 0))
    return conn(ip, sock=ch)


def main():
    b = conn(BASTION)
    bt = b.get_transport()

    # ---- 1) 从 01 下载 runc 到本机内存 ----
    print("[1] 从 01 (%s) SFTP 下载 %s ..." % (SRC, SRC_RUNC))
    c01 = tunnel(bt, SRC)
    sftp01 = c01.open_sftp()
    bio = io.BytesIO()
    sftp01.getfo(SRC_RUNC, bio)
    data = bio.getvalue()
    sftp01.close()
    c01.close()
    print("    下载成功, 字节数=%d, sha256=%s" % (len(data),
          __import__("hashlib").sha256(data).hexdigest()))
    if len(data) < 100000 or b"ELF" not in data[:4]:
        print("[!] 下载的不是有效 ELF 二进制，中止"); b.close(); return

    tmp = os.path.join(os.path.dirname(__file__), "runc_1.3.4_from_01.bin")
    with open(tmp, "wb") as f:
        f.write(data)
    print("    已缓存到 %s" % tmp)

    # ---- 2) 上传到 02 / 04 ----
    for ip in DSTS:
        print("\n################ 对齐 %s ################" % ip)
        c = tunnel(bt, ip)
        # 备份（仅当原文件是有效 ELF 才备份，避免把坏文件/空文件覆盖好备份）
        old = run(c, "echo '%s' | sudo -S -p '' sh -c \"head -c4 %s | xxd -p\"" % (PASS, DST_RUNC))
        is_elf = old.strip() == "7f454c46"
        if is_elf:
            run(c, "echo '%s' | sudo -S -p '' cp -n %s %s.bak.20261103 2>/dev/null; echo backed" % (PASS, DST_RUNC, DST_RUNC))
            print("    原 runc 是有效 ELF，已备份 -> %s.bak.20261103" % DST_RUNC)
        else:
            print("    原 runc 非有效 ELF(损坏/空)，直接覆盖（无备份必要）")

        # 先把新 runc 写到 /tmp，再用 sudo mv 到 /usr/bin（SFTP 不能直接写 root 目录）
        tmppath = "/tmp/runc_new_1.3.4"
        sftp = c.open_sftp()
        with sftp.open(tmppath, "wb") as rf:
            rf.write(data)
        sftp.close()
        run(c, "echo '%s' | sudo -S -p '' mv -f %s %s && chmod 755 %s && echo MOVED" % (PASS, tmppath, DST_RUNC, DST_RUNC))
        # 验证
        newv = run(c, "echo '%s' | sudo -S -p '' %s --version 2>/dev/null | head -1" % (PASS, DST_RUNC))
        newsha = run(c, "echo '%s' | sudo -S -p '' sha256sum %s" % (PASS, DST_RUNC))
        print("    [新] %s" % newv)
        print("    [sha256] %s" % newsha)
        # runc create 验证：用本地镜像起临时容器
        img = run(c, "echo '%s' | sudo -S -p '' docker images --format '{{.Repository}}:{{.Tag}}' | head -1" % PASS).splitlines()
        img = img[0] if img else ""
        if img:
            rc, o = "", run(c, "echo '%s' | sudo -S -p '' timeout 60 docker run --rm %s echo RUNC_CREATE_OK 2>&1 | tail -3" % (PASS, img), t=90)
            print("    [runc create 验证] %s" % (o.strip() or rc))
        else:
            print("    [runc create 验证] 无本地镜像，跳过")
        c.close()

    b.close()
    print("\n=== 对齐完成（SFTP 二进制流，未重启 docker，零中断）===")


if __name__ == "__main__":
    main()

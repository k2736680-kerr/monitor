"""
只读核查 runc 可移植性：各 worker 的 runc 路径/架构/md5/可写性。
目的：确认能否把 01/05(runc 1.3.4) 或 03(1.5.2) 的 runc 拷到 02/04(1.1.12) 对齐版本。
只读，不拷不写。
"""
import paramiko, json, urllib.request

BASTION = "10.0.30.155"
USER = "hadoop"
PASS = "hdfs@100.com"


def get_ip_map():
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    d = json.loads(opener.open("http://%s:9090/api/v1/targets" % BASTION, timeout=10).read().decode())
    m = {}
    for t in d.get("data", {}).get("activeTargets", []):
        inst = t.get("labels", {}).get("instance", "")
        if inst.startswith("worker-"):
            m[inst] = t.get("scrapeUrl", "").split("//", 1)[-1].split(":")[0]
    return m


def connect(host, sock=None):
    cli = paramiko.SSHClient()
    cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    cli.connect(host, port=22, username=USER, password=PASS, timeout=25,
                allow_agent=False, look_for_keys=False, sock=sock)
    return cli


def run(cli, cmd, timeout=40):
    i, o, e = cli.exec_command(cmd, timeout=timeout)
    out = o.read().decode("utf-8", "replace").strip()
    return out if out else e.read().decode("utf-8", "replace").strip()


def main():
    ipmap = get_ip_map()
    b = connect(BASTION)
    trans = b.get_transport()
    rows = {}
    for name in sorted(ipmap):
        ip = ipmap[name]
        chan = trans.open_channel("direct-tcpip", (ip, 22), ("", 0))
        c = connect(ip, sock=chan)
        r = {}
        r["runc_path"] = run(c, "command -v runc 2>/dev/null || echo NA")
        r["arch"] = run(c, "uname -m")
        r["sha256"] = run(c, "sha256sum $(command -v runc) 2>/dev/null | awk '{print $1}'")
        r["file_ok"] = run(c, "echo %s | sudo -S -p '' [ -w $(command -v runc) ] 2>/dev/null && echo WRITABLE || echo NOT_WRITABLE" % PASS)
        r["docker_holds"] = run(c, "echo %s | sudo -S -p '' fuser $(command -v runc) 2>&1 | head -1 || echo NO_LOCK" % PASS)
        rows[name] = r
        c.close()
    b.close()
    print("=== runc 可移植性核查（只读）===")
    for n, r in rows.items():
        print(f"\n{n} ({ipmap[n]}):")
        print(f"  runc_path = {r['runc_path']}")
        print(f"  arch      = {r['arch']}")
        print(f"  sha256    = {r['sha256']}")
        print(f"  writable  = {r['file_ok']}")
        print(f"  lock      = {r['docker_holds']}")
    # 版本小结
    print("\n=== 版本对照 ===")
    vers = {
        "worker-01": "runc 1.3.4", "worker-02": "runc 1.1.12", "worker-03": "runc 1.5.2",
        "worker-04": "runc 1.1.12", "worker-05": "runc 1.3.4",
    }
    for k, v in vers.items():
        flag = "  <-- 有 time-ns bug，曾/将炸" if "1.1.12" in v else "  OK"
        print(f"  {k}: {v}{flag}")


if __name__ == "__main__":
    main()

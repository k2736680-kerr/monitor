"""
只读对比 worker-01~05 的 docker 环境，定位 04 为什么单独翻车。
所有命令只读，不改任何东西。
访问方式：先 SSH 10.0.30.155 跳板，再 direct-tcpip 到各 worker。
"""
import paramiko, json, urllib.request, urllib.error

BASTION = "10.0.30.155"
USER = "hadoop"
PASS = "hdfs@100.com"


def get_ip_map():
    """从 Prometheus 拉 worker-01~05 的真实 IP（解析 scrapeUrl 主机部分）。"""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        raw = opener.open("http://%s:9090/api/v1/targets" % BASTION, timeout=10).read().decode()
    except Exception as e:
        print("Prometheus 拉取失败:", e)
        return {}
    d = json.loads(raw)
    m = {}
    for t in d.get("data", {}).get("activeTargets", []):
        inst = t.get("labels", {}).get("instance", "")
        if inst.startswith("worker-"):
            url = t.get("scrapeUrl", "")
            # http://10.0.30.54:9100/metrics -> 10.0.30.54
            host = url.split("//", 1)[-1].split(":", 1)[0] if "//" in url else url.split(":")[0]
            m[inst] = host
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
    err = e.read().decode("utf-8", "replace").strip()
    return out if out else (err if err else "(empty)")


def main():
    ipmap = get_ip_map()
    print("=== worker IP 映射 ===")
    for k in sorted(ipmap):
        print("  %s -> %s" % (k, ipmap[k]))

    b = connect(BASTION)
    trans = b.get_transport()

    for name in sorted(ipmap):
        ip = ipmap[name]
        print("\n################ %s (%s) ################" % (name, ip))
        try:
            chan = trans.open_channel("direct-tcpip", (ip, 22), ("", 0))
            c = connect(ip, sock=chan)
        except Exception as ex:
            print("  跳板连接失败:", ex)
            continue
        try:
            print("[docker server Ver] " + run(c, "docker version --format '{{.Server.Version}}' 2>/dev/null || echo NA"))
            print("[runc]            " + run(c, "runc --version 2>/dev/null | head -1 || echo NA"))
            print("[kernel]          " + run(c, "uname -r"))
            print("[daemon.json]     " + run(c, "echo %s | sudo -S -p '' cat /etc/docker/daemon.json 2>/dev/null || echo NO_FILE" % PASS))
            print("[容器数]          " + run(c, "echo %s | sudo -S -p '' docker ps -q 2>/dev/null | wc -l" % PASS) + " running")
            print("[time-ns 探测]    " + run(c,
                "sudo -S -p '' sh -c 'unshare --time echo TIME_OK' 2>&1 <<< '%s' | tail -1" % PASS if False else
                "echo %s | sudo -S -p '' sh -c 'unshare --time echo TIME_OK' 2>&1 | tail -1" % PASS))
        finally:
            c.close()
    b.close()
    print("\n=== DONE (只读，未改动) ===")


if __name__ == "__main__":
    main()

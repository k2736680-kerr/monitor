# -*- coding: utf-8 -*-
"""
临时静默 Grafana 告警「生产 MySQL 不可用」(uid=prod-mysql-down)

用法:
    python silence-mysql-alert.py create --minutes 30      # 建静默
    python silence-mysql-alert.py list                     # 列出当前静默
    python silence-mysql-alert.py expire <silenceID>       # 提前解除

说明:
- 只按 alertname=生产 MySQL 不可用 匹配，不动规则本体、不动通知策略。
- 到点自动失效，无需回滚。
- 本机有 Mihomo，请求一律不走代理。
"""
import argparse
import base64
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

GRAFANA = "http://10.0.30.155:3002"
AUTH = base64.b64encode(b"admin:34125789").decode()
HDRS = {"Authorization": "Basic " + AUTH, "Content-Type": "application/json"}
SILENCES = "/api/alertmanager/grafana/api/v2/silences"

ALERTNAME = "生产 MySQL 不可用"
MATCHERS = [{"name": "alertname", "value": ALERTNAME, "isRegex": False, "isEqual": True}]

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def req(method, path, body=None):
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    r = urllib.request.Request(GRAFANA + path, data=data, headers=HDRS, method=method)
    try:
        with opener.open(r, timeout=30) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return resp.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"raw": raw}


def iso(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local(ts):
    return datetime.fromtimestamp(ts).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")


def cmd_create(minutes):
    now = time.time()
    end = now + minutes * 60
    body = {
        "matchers": MATCHERS,
        "startsAt": iso(now),          # 立即生效（不做未来生效的缓冲）
        "endsAt": iso(end),
        "createdBy": "ops-temporary",
        "comment": "临时静默 %d 分钟（10.0.10.3 exporter 抖动排查中），到点自动恢复" % minutes,
    }
    st, resp = req("POST", SILENCES, body)
    print("[create] HTTP %s" % st)
    if st not in (200, 201, 202):
        print(json.dumps(resp, ensure_ascii=False)[:800])
        return 1
    sid = resp.get("silenceID") or resp.get("id")
    print("  silenceID = %s" % sid)
    print("  生效: %s  (%s)" % (local(now), iso(now)))
    print("  到期: %s  (%s)" % (local(end), iso(end)))
    print("  匹配: alertname = %s" % ALERTNAME)
    return 0


def parse_ts(s):
    """解析 Grafana 返回的 ISO8601（可能是 .000Z 毫秒形式）为 epoch 秒。"""
    if not s:
        return None
    t = s.replace("Z", "+00:00")
    # 截断到微秒精度（Python 最多支持 6 位小数）
    if "." in t:
        head, rest = t.split(".", 1)
        frac, _, tz = rest.partition("+")
        t = head + "." + (frac + "000000")[:6] + ("+" + tz if tz else "+00:00")
    return datetime.fromisoformat(t).timestamp()


def cmd_list():
    st, resp = req("GET", SILENCES)
    print("[list] HTTP %s" % st)
    if not isinstance(resp, list):
        print(json.dumps(resp, ensure_ascii=False)[:600])
        return 1
    if not resp:
        print("  当前没有静默")
        return 0
    now = time.time()
    for s in resp:
        ms = ", ".join("%s%s%s" % (m["name"], "=" if m["isEqual"] else "!=", m["value"]) for m in s.get("matchers", []))
        ends = s.get("endsAt", "")
        starts = s.get("startsAt", "")
        state = (s.get("status") or {}).get("state", "?")
        te, ts = parse_ts(ends), parse_ts(starts)
        left = int((te - now) / 60) if te else None
        lefts = ("%d 分钟后到期" % left) if (left is not None and left > 0) else "已到期"
        print("  id=%s  state=%s" % (s.get("id"), state))
        print("    匹配: %s" % ms)
        print("    生效: %s  到期: %s  (%s)" % (
            local(ts) if ts else starts, local(te) if te else ends, lefts))
        print("    备注: %s" % s.get("comment", ""))
    return 0


def cmd_expire(sid):
    st, resp = req("DELETE", SILENCES + "/" + sid)
    print("[expire] HTTP %s %s" % (st, json.dumps(resp, ensure_ascii=False)[:300] if resp else ""))
    return 0 if st in (200, 202, 204) else 1


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create"); c.add_argument("--minutes", type=int, default=30)
    sub.add_parser("list")
    e = sub.add_parser("expire"); e.add_argument("sid")
    a = ap.parse_args()
    if a.cmd == "create":
        sys.exit(cmd_create(a.minutes))
    if a.cmd == "list":
        sys.exit(cmd_list())
    if a.cmd == "expire":
        sys.exit(cmd_expire(a.sid))


if __name__ == "__main__":
    main()
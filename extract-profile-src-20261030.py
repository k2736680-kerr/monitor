# -*- coding: utf-8 -*-
"""从 Grafana sourcemap 里抽出个人菜单渲染 name/login 的源码。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=20)


def run(cmd, timeout=120):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode("utf-8", "replace"), e.read().decode("utf-8", "replace")


# 1481 含 kiosk mode。在 map 里找 sources 路径和 login 字段。
out, err = run(
    "docker exec grafana sh -c \"python3 - <<'PY'\n"
    "import re\n"
    "p='/usr/share/grafana/public/build/1481.02bafd96779dede4dcdb.js.map'\n"
    "try:\n"
    "  data=open(p).read()\n"
    "except Exception as e:\n"
    "  print('no py or file', e); raise SystemExit\n"
    "print('len', len(data))\n"
    "for m in re.finditer(r'ProfileButton|user\\\\.login|description:', data):\n"
    "  pass\n"
    "print('profile', data.find('ProfileButton'))\n"
    "print('kiosk', data.find('kiosk mode'))\n"
    "PY\""
)
print(out[:1500])
print(err[:400])
c.close()

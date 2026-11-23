"""只读：宝塔软件列表里有没有 Apache / PostgreSQL，以及版本。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.56", 22, "kerr", "kerr198", timeout=20,
          allow_agent=False, look_for_keys=False)
cmd = r"""echo kerr198 | sudo -S -p '' bash -c '
echo === soft list names ===
python3 - << "PY"
import json
p="/www/server/panel/data/softList.conf"
try:
    data=json.load(open(p))
except Exception as e:
    print("load fail", e)
    raise SystemExit
items=data if isinstance(data, list) else data.get("list") or data.get("soft") or []
print("count", len(items), "type", type(data).__name__)
keys=("apache","nginx","pgsql","postgres","mysql","python","wsgi")
for it in items:
    name=str(it.get("name",""))+" "+str(it.get("title",""))
    low=name.lower()
    if any(k in low for k in keys):
        vers=it.get("versions") or it.get("version") or ""
        print(it.get("name"), "|", it.get("title"), "|", vers)
PY
'"""
_in, stdout, stderr = c.exec_command(cmd, timeout=30, get_pty=False)
print(stdout.read().decode("utf-8", "replace")[:5000])
err = stderr.read().decode("utf-8", "replace")
if err.strip() and "password" not in err.lower():
    print("[stderr]", err[:400])
c.close()

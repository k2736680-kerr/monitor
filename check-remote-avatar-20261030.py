# -*- coding: utf-8 -*-
"""确认头像链路只活在 10.0.30.155 上，并把源码放到远端。"""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("10.0.30.155", username="kerr", password="hdfs@100.com", timeout=20)


def run(cmd, timeout=60):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    out = o.read().decode("utf-8", "replace")
    err = e.read().decode("utf-8", "replace")
    return o.channel.recv_exit_status(), out, err


code, out, err = run(
    "echo '=== oidc ==='; docker inspect jenkins-dingtalk-oidc --format 'restart={{.HostConfig.RestartPolicy.Name}} status={{.State.Status}}'; "
    "echo '=== grafana env ==='; docker inspect grafana --format '{{range .Config.Env}}{{println .}}{{end}}' | grep GRAVATAR; "
    "echo '=== mounts oidc ==='; docker inspect jenkins-dingtalk-oidc --format '{{range .Mounts}}{{.Source}} -> {{.Destination}} {{.Mode}}{{println}}{{end}}'; "
    "echo '=== avatar file ==='; ls -la /data/stacks/jenkins-dingtalk-oidc/data/avatars.json; "
    "echo '=== go on host ==='; command -v go || echo NO_GO; "
    "echo '=== self curl ==='; python3 -c \"import json,hashlib,urllib.request; d=json.load(open('/data/stacks/jenkins-dingtalk-oidc/data/avatars.json')); h=next(iter(d)); r=urllib.request.urlopen('http://127.0.0.1:39323/avatar/'+h, timeout=10); b=r.read(16); print(r.status, r.headers.get('Content-Type'), b[:3])\""
)
print(out)
print(err)
print("exit", code)
c.close()

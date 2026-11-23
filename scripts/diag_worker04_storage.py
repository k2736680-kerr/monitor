#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""diag_worker04_storage.py — 只读诊断 worker-04 docker 存储损坏层级"""
import paramiko

JUMP="10.0.30.155"; TARGET="10.0.30.54"; USER="hadoop"; PASS="hdfs@100.com"

def ssh(host, via=None):
    c=paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    if via:
        t=via.get_transport(); ch=t.open_channel("direct-tcpip",(host,22),(JUMP,22))
        c.connect(TARGET,username=USER,password=PASS,sock=ch,timeout=20)
    else:
        c.connect(host,username=USER,password=PASS,timeout=20)
    return c

def run(c,cmd):
    i,o,e=c.exec_command(cmd,timeout=60)
    return o.read().decode("utf-8","replace").strip(), e.read().decode("utf-8","replace").strip()

jump=ssh(JUMP); tgt=ssh(TARGET,via=jump)
for label,cmd in [
    ("[systemctl status docker]", "echo %s | sudo -S systemctl status docker --no-pager -n 3 2>&1 | head -12" % PASS),
    ("[docker version]", "echo %s | sudo -S docker version --format 'Server Version: {{.Server.Version}}'" % PASS),
    ("[uname -a]", "uname -a"),
    ("[runc version]", "echo %s | sudo -S runc --version 2>&1 | head -3" % PASS),
    ("[docker images 关键]", "echo %s | sudo -S docker images --format '{{.Repository}}:{{.Tag}} {{.ID}} {{.Size}}' | grep -iE 'ray-cluster|node-exporter|ray' " % PASS),
    ("[docker images 总数]", "echo %s | sudo -S docker images -q 2>/dev/null | wc -l" % PASS),
    ("[overlay2 目录]", "echo %s | sudo -S ls /var/lib/docker/ 2>/dev/null" % PASS),
    ("[overlay2 层数]", "echo %s | sudo -S ls /var/lib/docker/overlay2/ 2>/dev/null | wc -l" % PASS),
    ("[journalctl docker runc 错]", "echo %s | sudo -S journalctl -u docker --no-pager --since '30 min ago' 2>/dev/null | grep -iE 'runc|namespace|overlay|error' | tail -15" % PASS),
    ("[unprivileged_userns]", "cat /proc/sys/kernel/unprivileged_userns_clone 2>/dev/null; echo '---'; cat /proc/sys/user/max_user_namespaces 2>/dev/null" ),
    ("[当前容器状态]", "echo %s | sudo -S docker ps -a --format '{{.Names}} {{.Status}}'" % PASS),
]:
    out,err=run(tgt,cmd)
    print(label)
    print("  " + (out.replace("\n","\n  ") or err or "(空)"))
    print()
tgt.close(); jump.close()

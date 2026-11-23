#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""diag_kernel_namespace.py — 只读核证 runc time-namespace 故障的根因层"""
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

print("=== 内核版本 ===")
print("  "+run(tgt,"uname -r")[0])

print("\n=== 内核是否编译 time namespace (CONFIG_TIME_NS) ===")
out,err=run(tgt,"grep CONFIG_TIME_NS /boot/config-$(uname -r) 2>/dev/null || echo 'NO_CONFIG_FILE'")
print("  "+(out or err or "(空)"))

print("\n=== 手动测试内核能否建 time namespace ===")
out,err=run(tgt,"unshare --time --fork echo TIME_NS_OK 2>&1; echo '---user+time---'; unshare --user --time --fork echo USER_TIME_OK 2>&1")
print("  "+out.replace("\n","\n  "))
if err: print("  stderr:",err[:200])

print("\n=== runc 二进制路径/版本 ===")
out,_=run(tgt,"echo %s | sudo -S which runc; echo %s | sudo -S runc --version | head -1"% (PASS,PASS))
print("  "+out.replace("\n","\n  "))

print("\n=== dockerd 用的 containerd runc shim 版本 ===")
out,_=run(tgt,"echo %s | sudo -S docker info 2>/dev/null | grep -iE 'runc|containerd version'"%PASS)
print("  "+out.replace("\n","\n  "))

print("\n=== dmesg 最近 runc/namespace 相关 (只读) ===")
out,_=run(tgt,"echo %s | sudo -S dmesg 2>/dev/null | grep -iE 'namespace|runc|time' | tail -5 || echo 'dmesg 无权限/空'")
print("  "+(out or "(空)"))

tgt.close(); jump.close()
print("\nDONE")

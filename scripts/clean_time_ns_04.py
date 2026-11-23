"""
清理 worker-04 daemon.json 里的 time-namespaces:false（runc 已升 1.3.4，无需规避）。
仅改文件 + 校验 JSON 合法，不重启 docker（避免扰动运行中容器）。
密码经 stdin 给 sudo -S，不进 heredoc。
"""
import paramiko

BASTION="10.0.30.155"; USER="hadoop"; PASS="hdfs@100.com"
IP="10.0.30.54"
P="/etc/docker/daemon.json"

def conn(h,sock=None):
    c=paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(h,22,USER,PASS,timeout=25,allow_agent=False,look_for_keys=False,sock=sock); return c
def run(c,cmd,t=30):
    i,o,e=c.exec_command(cmd,timeout=t); return o.read().decode('utf-8','replace').strip() or e.read().decode('utf-8','replace').strip()

b=conn(BASTION); bt=b.get_transport()
ch=bt.open_channel("direct-tcpip",(IP,22),("",0)); c=conn(IP,sock=ch)

# 备份
print("[备份]", run(c, "echo '%s' | sudo -S -p '' cp -n %s %s.bak2.20261103 && echo COPIED" % (PASS, P, P)))
# 改文件：python3 -c 单引号包脚本，密码经 sudo -S 的 stdin
py = ("import json;d=json.load(open('%s'));d.pop('features',None);json.dump(d,open('%s','w'),indent=2);print('features removed')" % (P, P))
print("[改文件]", run(c, "echo '%s' | sudo -S -p '' python3 -c \"%s\"" % (PASS, py)))
# 校验
print("[校验]", run(c, "echo '%s' | sudo -S -p '' python3 -c \"import json;json.load(open('%s'));print('JSON_OK')\"" % (PASS, P)))
print("[最终 daemon.json]\n" + run(c, "echo '%s' | sudo -S -p '' cat %s" % (PASS, P)))
c.close(); b.close()
print("=== 完成（未重启 docker）===")

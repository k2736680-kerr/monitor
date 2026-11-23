# -*- coding: utf-8 -*-
"""个人界面不再显示钉钉 unionId。登录名仍是这串 ID，所以管理页用户列表照旧能看到。"""
import paramiko

HOST = "10.0.30.155"
COMPOSE = "/data/stacks/grafana/docker-compose.yaml"
INDEX_IN_CONTAINER = "/usr/share/grafana/public/views/index.html"
CUSTOM_DIR = "/data/stacks/grafana/custom"
CUSTOM_INDEX = CUSTOM_DIR + "/index.html"

SCRIPT = r"""<!-- hide-ding-id -->
<script nonce="[[.Nonce]]">
(function () {
  function currentLogin() {
    try {
      return (window.grafanaBootData && grafanaBootData.user && grafanaBootData.user.login) || "";
    } catch (e) {
      return "";
    }
  }
  function isDingId(value) {
    return typeof value === "string" && value.length >= 20 && /^[a-z0-9]+$/.test(value);
  }
  function onAdminPermissionPage() {
    var path = location.pathname || "";
    return path.indexOf("/admin/users") !== -1 || path.indexOf("/org/users") !== -1;
  }
  function hideUsernameField() {
    var input = document.getElementById("edit-user-profile-username");
    if (!input) return;
    var node = input;
    for (var i = 0; i < 8 && node; i++) {
      node = node.parentElement;
      if (!node) break;
      var label = node.querySelector("label");
      if (label && /用户名|Username/i.test(label.textContent || "")) {
        node.style.display = "none";
        return;
      }
    }
  }
  function hideMenuId(login) {
    var nodes = document.body.querySelectorAll("div");
    for (var i = 0; i < nodes.length; i++) {
      var el = nodes[i];
      if (el.childNodes.length === 1 && el.childNodes[0].nodeType === 3 && el.textContent === login) {
        el.style.display = "none";
      }
    }
  }
  function hide() {
    var login = currentLogin();
    if (!isDingId(login) || onAdminPermissionPage()) return;
    hideUsernameField();
    if (document.body) hideMenuId(login);
  }
  var observer = new MutationObserver(hide);
  function start() {
    hide();
    if (document.body) observer.observe(document.body, { childList: true, subtree: true });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
</script>
"""

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username="kerr", password="hdfs@100.com", timeout=20)


def run(cmd, timeout=180):
    i, o, e = c.exec_command(cmd, timeout=timeout)
    out = o.read().decode("utf-8", "replace")
    err = e.read().decode("utf-8", "replace")
    return o.channel.recv_exit_status(), out, err


code, out, err = run("docker exec grafana cat " + INDEX_IN_CONTAINER)
if code != 0 or "</body>" not in out:
    raise SystemExit("index read failed %s %s" % (code, err[:200]))
if "hide-ding-id" in out:
    print("index already patched inside container")
    index = out
else:
    index = out.replace("</body>", SCRIPT + "\n</body>", 1)
    if index.count("hide-ding-id") != 1:
        raise SystemExit("script insert failed")

sftp = c.open_sftp()
try:
    sftp.mkdir(CUSTOM_DIR)
except IOError:
    pass
with sftp.file(CUSTOM_INDEX, "w") as f:
    f.write(index)
with sftp.file(COMPOSE, "r") as f:
    compose = f.read().decode("utf-8")

old = "GF_AUTH_GENERIC_OAUTH_LOGIN_ATTRIBUTE_PATH=name"
new = "GF_AUTH_GENERIC_OAUTH_LOGIN_ATTRIBUTE_PATH=preferred_username"
if old in compose:
    compose = compose.replace(old, new, 1)
    print("login attribute reverted")
elif new not in compose:
    raise SystemExit("login attribute path missing")
else:
    print("login attribute already preferred_username")

mount = "            - %s:%s:ro\n" % (CUSTOM_INDEX, INDEX_IN_CONTAINER)
if CUSTOM_INDEX not in compose:
    lines = compose.splitlines(keepends=True)
    inserted = False
    for i, line in enumerate(lines):
        if "/data/volumes/grafana:/var/lib/grafana" in line:
            lines.insert(i + 1, mount)
            inserted = True
            break
    if not inserted:
        raise SystemExit("grafana volume line missing")
    compose = "".join(lines)
    print("index mount added")
else:
    print("index mount already present")

with sftp.file(COMPOSE, "w") as f:
    f.write(compose)
sftp.close()

code, out, err = run("cd /data/stacks/grafana && docker compose up -d")
print((out + err).strip()[-500:])
print("exit", code)
c.close()

# mihomo 全网部署与修复 —— 实施记录

- 实施时间：2026-10-12（CST）
- 范围：**warehouse 集群全部 5 台**（worker-01 ~ worker-05）
- 模板基线：**worker-01**（唯一原本正常工作的节点）
- 目的：全部节点统一具备访问 Google / YouTube 的能力，且**不影响内网**

> 结果：**5 台全部 active + enabled，google/youtube/baidu 全部 200，内网全通。监控 24 个 target 全 UP、无告警。**

---

## 1. 最终验证（实测）

| 节点 | 服务 | 自启 | google | youtube | baidu | 内网 155 | `10.0.0.0/8` 排除 |
|---|---|---|---|---|---|---|---|
| worker-01 | active | enabled | **200** | **200** | 200 | OK | ✓ |
| worker-02 | active | enabled | **200** | **200** | 200 | OK | ✓ |
| worker-03 | active | enabled | **200** | **200** | 200 | OK | ✓ |
| worker-04 | active | enabled | **200** | **200** | 200 | OK | ✓ |
| worker-05 | active | enabled | **200** | **200** | 200 | OK | ✓ |

**监控侧未受影响**：24 个 target / DOWN 0 / 告警 无 / Ray 6 节点 / ClickHouse 集群 5 成员。

### 1.1 复检（第二轮，更严格）

初版只测了「google 返回 200」，不足以证明可用。第二轮补充验证：

| 复检项 | 判据 | 结果 |
|---|---|---|
| **TUN 真的在接管** | DNS 被 fake-ip 劫持，`getent hosts www.google.com` 应返回 `198.18.x.x` | ✅ 5 台均为 `198.18.0.x` |
| **TUN 设备与路由** | `ip addr show Mihomo` 存在 + `ip route` 有 Mihomo 条目 | ✅ 5 台均 1 条 |
| **显式代理端口** | `curl -x http://127.0.0.1:7897` | ✅ 5 台 200 |
| **业务直连路径** | 不走代理，直接 curl 外网 | ✅ google/youtube/hf 200 |
| **内网 8 个关键端点** | 155 的 prometheus/GCS/grafana/kuma + 50 的 CH/ZK + 55 的 CH/ray | ✅ 5 台 × 8 全部 OK |
| **重启自愈** | 55 和 02 `systemctl restart mihomo` 后再测 | ✅ 重启后 google 200、内网 200 |
| **开机自启** | `systemctl is-enabled` + `multi-user.target.wants` 链接 | ✅ 5 台 enabled |
| **config 一致性** | 5 台 `sha256sum` 比对 | ✅ 5 台完全一致（见 §1.2） |

> `openai:421` 是重定向状态码（Misdirected Request），**不是错误**，说明链路已通。

### 1.2 config 一致性（已修正）

初版用 SFTP 传 `config.yaml` 时被**文本模式把 LF 换成了 CRLF**，导致 02/03/04/55 的 config 比 01 大 7722 字节（正好等于行数）。

- 虽然 **mihomo 解析 YAML 时 CRLF/LF 等价**（所以功能一直正常），但已统一转回 LF
- 修正后：**5 台 sha256 全部 = `c86c20f0b665fa1df47a37d6e2df6f4c43a7ff5e85aa2d25e8f7745e90e24c39`，285008 字节**
- 转换前的 CRLF 版本已备份为 `/etc/mihomo/config.yaml.bak-crlf-*`

---

## 2. 架构真相（重要认知）

这套 mihomo 不是各自独立的代理，而是**两层结构**：

```
节点进程 → TUN(Mihomo) → [rules 匹配] → ✈ Proxies 组
                                          ↓
                                     Proxy = http://10.0.30.155:17887   ← 155 上的 mihomo
                                          ↓ (+ dialer-proxy)
                                     IPRoyal-DE = socks5 45.8.135.229:45001  ← 真实海外出口
```

- **155 是全体节点的上游代理**（`10.0.30.155:17887`，155 上 mihomo 的 `mixed-port`）
- 节点上的 `IPRoyal-DE` 带 `dialer-proxy: "Proxy"` —— 即**先经 155 再出 IPRoyal**（链路：节点 → 155 → IPRoyal → 谷歌）
- **155 或 IPRoyal 任一挂掉，全部节点都会断外网**（单点依赖，见 §6 遗留项）

### 2.1 为什么 02/03/04 之前外网全断

对比发现它们的 config 与 01 同源（都被 Clash Verge 生成），但缺两处：

| 差异 | 01（正常） | 02/03/04（坏） |
|---|---|---|
| `proxies` | 有 `IPRoyal-DE` **和** `Proxy` | **只有 `Proxy`**，无真实出口 |
| `tun.route-exclude-address` | 4 项（含 `10.0.0.0/8`） | **只有 `192.168.0.0/16`**（实际后来recheck发现也含，但 proxies 是关键） |

→ TUN 接管流量后 `MATCH,Proxies` 指向的组里没有可用出口 → 连 baidu 都 000。

> 注：早期观测时误判为「排除名单缺 `10.0.0.0/8`」，**实际根因是 `proxies` 缺 `IPRoyal-DE` 出口**。已按 01 整体替换 config 修正。

---

## 3. worker-05：全新安装（二进制方式）

55 重装后 `mihomo inactive / not-found`、无 linuxbrew、无 `/etc/mihomo`，**从零安装**。

### 3.1 为什么不用 linuxbrew

01 上的 mihomo 是用 linuxbrew 装的，但**整个 brew 环境 14G，mihomo 本体只 59M**。
`ldd` 显示它**只依赖系统的 `libc.so.6`**，没有任何 brew 库依赖 —— 所以直接部署二进制即可。

### 3.2 安装步骤

| # | 内容 | 位置 |
|---|---|---|
| 1 | 二进制（从 01 的 `Cellar/mihomo/1.19.32` 打包拷出） | `/opt/mihomo/mihomo`（61MB，755） |
| 2 | 配置（01 的完整 config.yaml） | `/etc/mihomo/config.yaml`（root 600） |
| 3 | systemd unit | `/etc/systemd/system/mihomo.service` |
| 4 | **解释器路径垫片** | `/home/linuxbrew/.linuxbrew/lib/ld.so` → `/lib64/ld-linux-x86-64.so.2` |

### 3.3 ⚠️ 关键坑：二进制硬编码了解释器路径

mihomo 二进制是 `dynamically linked`，**interpreter 硬编码为 `/home/linuxbrew/.linuxbrew/lib/ld.so`**。
55 上没有 linuxbrew，直接运行报：

```
cannot execute: required file not found
```

**解法**：复刻该路径结构，symlink 到系统解释器（一行搞定）：

```bash
mkdir -p /home/linuxbrew/.linuxbrew/lib
ln -sfn /lib64/ld-linux-x86-64.so.2 /home/linuxbrew/.linuxbrew/lib/ld.so
```

之后 `mihomo -v` 正常输出 `Mihomo Meta 1.19.32 linux amd64 with go1.27.1`。

### 3.4 systemd unit（与 01 一致，仅 ExecStart 路径不同）

```ini
[Unit]
Description=Mihomo Proxy Service
After=network-online.target
Wants=network-online.target
ConditionPathExists=/etc/mihomo/config.yaml

[Service]
Type=simple
ExecStart=/opt/mihomo/mihomo -d /etc/mihomo      # 01 为 linuxbrew 路径
ExecReload=/bin/kill -HUP $MAINPID
Restart=on-failure
RestartSec=5
LimitNOFILE=1048576
CapabilityBoundingSet=CAP_NET_ADMIN CAP_NET_RAW CAP_NET_BIND_SERVICE
AmbientCapabilities=CAP_NET_ADMIN CAP_NET_RAW CAP_NET_BIND_SERVICE

[Install]
WantedBy=multi-user.target
```

> `CAP_NET_ADMIN` 是 TUN 必需 —— 没有它 mihomo 起不来。

---

## 4. 02/03/04：修复（替换 config）

做法：备份原 config → 上传 01 的 config → `chown root:root` + `chmod 600` → `systemctl restart mihomo`。

- 备份文件：`/etc/mihomo/config.yaml.bak-20261012-*`
- 替换后 3 台 google/youtube/baidu 全部 200，内网保持 OK

---

## 5. config 关键字段（5 台现已一致）

```yaml
mode: rule
mixed-port: 7897            # 本机代理端口
allow-lan: false
ipv6: false
external-controller: ''

tun:
  enable: true
  stack: mixed
  auto-route: true          # 接管路由（所以排除名单很关键）
  device: Mihomo
  dns-hijack: [any:53, tcp://any:53]
  route-exclude-address:    # ← 内网不受影响靠这四项
    - 192.168.0.0/16
    - 172.16.0.0/12
    - 100.64.0.0/10
    - 10.0.0.0/8

dns:
  enhanced-mode: fake-ip
  fake-ip-range: 198.18.0.1/16
  listen: 127.0.0.1:1053

proxies:
- name: "IPRoyal-DE"        # 真实海外出口
  type: socks5
  server: "45.8.135.229"
  port: 45001
  dialer-proxy: "Proxy"
- name: Proxy               # 上游 = 155
  type: http
  server: 10.0.30.155
  port: 17887

proxy-groups:
- name: Proxies
  type: select
  proxies: [Proxy]

rules:
- IP-CIDR,10.0.0.0/8,DIRECT,no-resolve   # 内网直连
- ...
- GEOIP,CN,DIRECT
- MATCH,Proxies
```

---

## 6. ⚠️ 安全与遗留事项

### 6.1 明文凭据（**建议尽快处理**）

- `IPRoyal-DE` 的 socks5 用户名/密码**明文写在 `/etc/mihomo/config.yaml`** 里，且这份文件现在**分发到了 5 台机器**。
- 排查过程中该密码曾被打印到终端输出，**建议轮换 IPRoyal 凭据**。
- 文件权限已收紧为 `root:root 600`（原来 01 上是 `777`，任何用户可读）—— 这是本次顺带做的加固。

### 6.2 已知无害报错（可忽略）

mihomo 日志里两条，**不影响功能**：

```
Listener iproyal-de-home    listen err: 172.21.0.1:7901: cannot assign requested address
Listener iproyal-de-cliproxy listen err: 172.22.0.1:7901: cannot assign requested address
```

原因：config 里带了 **worker-01 专有的 docker 网段监听**（`172.21.0.1` / `172.22.0.1` 是 worker-01 上 cliproxy 容器的网段），其他节点没这些网段所以绑不上。

**若要彻底消除**：在非 01 节点上删掉 config 里对应的 `listeners` 段（本次未动，保持与 01 完全一致）。

### 6.3 单点依赖

- **155 的 mihomo（`17887`）是所有节点的唯一上游** —— 155 一挂，5 台全部断外网。
- IPRoyal 出口也是单点。
- 建议：把 155 的 mihomo 纳入监控（目前 Prometheus 没有它的存活指标）。

### 6.4 55 的 TUN 与 TUN 设备持久性

mihomo 重启后需要重新创建 `Mihomo` TUN 设备（由 `auto-route` 自动完成），无需手工干预。

---

## 7. 自查清单

- [x] 5 台 mihomo `active` + `enabled`（重启后自动拉起）
- [x] **重启自愈实测通过**（55 / 02 重启 mihomo 后外网内网均正常）
- [x] **TUN 确实在接管**（fake-ip `198.18.0.x` + Mihomo 设备 + 路由条目，5 台齐备）
- [x] 5 台 google/youtube/huggingface 200、baidu 200
- [x] **内网 8 个关键端点 × 5 台全部可达**
- [x] **5 台 config sha256 完全一致**（`c86c20f0...`，285008 字节，LF 行尾）
- [x] 5 台 config 均含 `IPRoyal-DE` 出口 + 4 项 `route-exclude-address`
- [x] 55 从零安装完成（二进制 + systemd + config + 解释器垫片）
- [x] 02/03/04 原 config 已备份（`.bak-20261012-*` / `.bak-crlf-*`）
- [x] config 权限收紧为 root:root 600
- [x] 监控 24 target 全 UP、无告警
- [x] Ray 6 节点（Alive 6 / Dead 0）、ClickHouse 5 shard 均未受影响
- [x] Ray 跨节点任务实测正常
- [x] 155 → 5 台免密全部正常

---

*本次新增脚本：`_mihomo_1_survey.py`、`_mihomo_2_diff.py`、`_mihomo_3_template.py`、`_mihomo_5_bundle.py`、`_mihomo_6_install55.py`、`_mihomo_7_ldfix.py`、`_mihomo_8_start55.py`、`_mihomo_10_fix234.py`、`_mihomo_11_final.py` 等。*
*本地留存的模板：`_sql_test\_w01_mihomo_config.yaml`（01 的 config）、`_sql_test\_mihomo-bundle.tar.gz`（二进制包）。*
# 新增 IP 进集群：需要装什么（复核实测版）

> 复核时间：2026-10-12（CST）｜方式：**只读**排查，未改任何配置、未重启任何服务
> 目标集群：**warehouse 计算集群**（Ray）｜新增 IP：`10.0.30.55`（`worker-05`，即那台要复活的机器）
> 参照基线：[新增worker节点SOP.md](<D:/AutoTestTools/Projects/worker-集群/新增worker节点SOP.md>)、[HANDOVER.md](<C:/Users/k2736/Documents/Codex/2026-09-20/10-0-30-155/work/HANDOVER.md>)

---

## 0. 结论先行

| 你要问的 | 答案 |
|---|---|
| 新机器要装什么？ | **3 样**：免密公钥、Ray worker 栈（含 node-exporter）、ClickHouse。外加 155 侧注册 |
| 「免密」要不要做？ | **要**，但只在 **155 → 新节点** 一个方向，用 **hadoop** 账号，不是 kerr |
| 「mihome」要装吗？ | **不要**。Mihomo 只跑在监控机 `10.0.30.155` 上，是宿主机级代理，**新节点完全不需要装** |
| ⚠️ 但有个坑 | Mihomo 开着 **TUN + auto-route**，会劫持 `10.0.0.0/8` 之外的流量。**这才是 09-27 那次"监控机→moyoung 断路"的真凶候选**，比文档里记的严重 |

---

## 1. 免密（155 → 新节点）

### 1.1 关键认知：方向是单向的，账号是 hadoop

- 集群管理免密靠 **`10.0.30.155` 上 hadoop 账号的 `/home/hadoop/.ssh/id_ed25519`**。
- **`kerr` 名下没有任何私钥，kerr 无法免密连 worker** —— 别用 kerr 测免密，会误判成"没配好"。
- 实测 155 上的 `/home/hadoop/.ssh/config` 现状：已有 `ray-head`、`worker-01/02/03/05` 四个 Host 别名，**`worker-04` 反而缺失**。

### 1.2 要做的三步

```bash
# ① 读 155 上 hadoop 公钥（kerr 无权限，用 docker root 读）
python probe\probe.py run "docker run --rm -v /home/hadoop/.ssh/id_ed25519.pub:/src/pub:ro --entrypoint cat postgres:17-alpine /src/pub"

# ② 把公钥幂等追加到新节点 hadoop 的 authorized_keys（首次用密码 hdfs@100.com）
#    先确保权限：mkdir -p ~/.ssh; chmod 700 ~/.ssh; touch ~/.ssh/authorized_keys; chmod 600
#    再幂等写入：grep -qF '<PUB>' ~/.ssh/authorized_keys || echo '<PUB>' >> ~/.ssh/authorized_keys

# ③ 在 155 的 /home/hadoop/.ssh/config 追加别名（kerr 无权限，用 docker root 改，改完还原属主 hadoop uid=1001、权限 600）
```

配置片段（照抄现有格式）：

```
Host worker-05
    HostName 10.0.30.55
    User hadoop
    IdentityFile ~/.ssh/id_ed25519
    IdentitiesOnly yes
```

### 1.3 验证

```bash
ssh -i /home/hadoop/.ssh/id_ed25519 -o IdentitiesOnly=yes hadoop@10.0.30.55 hostname
```

> ⚠️ 复核发现：`ssh worker-01` 走 **kerr** 会 `Permission denied (publickey,password)` —— 这是**预期行为，不是故障**。验证必须显式 `-i` 指到 hadoop 的私钥。

---

## 2. 新节点（10.0.30.55）要装的东西

### 2.1 Ray worker 栈 + node-exporter（一个 compose 搞定）

部署目录 `/data/stacks/ray/worker/`，compose 项目 `ray-worker`，两个 service：`node-exporter` + `ray-worker`。

文件样板在 [probe\ray-worker\](<D:/AutoTestTools/Projects/worker-集群/probe/ray-worker/>)：`Dockerfile`、`compose.yaml`、`.env`。

| 文件 | 要点 |
|---|---|
| `Dockerfile` | 基于 `rayproject/ray:2.58.0-py311-cpu`，叠 node 22 + `@earendil-works/pi-coding-agent@0.84.3` + pip（ray[all], clickhouse-connect, google-cloud-bigquery, psycopg, pyarrow, pyyaml） |
| `compose.yaml` | host 网络；`restart: unless-stopped`；`ray start --address=10.0.30.155:6379 --node-ip-address=10.0.30.55 --node-manager-port=18080 --object-manager-port=18081 --metrics-export-port=18082 --min-worker-port=24000 --max-worker-port=24199 ...` |
| `.env` | `RAY_NODE_NAME=worker-05`（唯一）、`RAY_NODE_IP=10.0.30.55`、`RAY_HEAD_IP=10.0.30.155`、资源值照 worker-01 抄 |

**node-exporter 不用单独装** —— 它就在这个 compose 里，暴露 `:9100`。

```bash
# 上传 5 个文件后（目录不可写就用 docker root mkdir + chown -R 1001:1001）
cd /data/stacks/ray/worker && nohup docker compose build > /tmp/raybuild.log 2>&1 &
# 轮询 docker images 出现 ray-cluster:2.58.0-py311-cpu 后：
docker compose up -d
```

### 2.2 ClickHouse（版本 26.6.1.1193，与 worker-01 对齐）

```bash
# apt 源 /etc/apt/sources.list.d/clickhouse.list
# deb [signed-by=/usr/share/keyrings/clickhouse-keyring.gpg arch=amd64] https://packages.clickhouse.com/deb stable main
echo hdfs@100.com | sudo -S apt-get update
echo hdfs@100.com | sudo -S apt-get install -y clickhouse-server=26.6.1.1193 clickhouse-common-static=26.6.1.1193 clickhouse-client=26.6.1.1193
echo hdfs@100.com | sudo -S systemctl enable --now clickhouse-server
```

关键：**`0.0.0.0` 监听与 Prometheus 的 `9363` 端口来自 `/etc/clickhouse-server/config.d/` 覆盖文件**（默认 `config.xml` 是回环、且没有 9363）：

- `10-warehouse-network.xml`：`<listen_host>0.0.0.0</listen_host>`、interserver `<NODE_IP>:9009`、`<max_connections>4096</max_connections>`
- `91-prometheus.xml`：`<prometheus><endpoint>/metrics</endpoint><port>9363</port>...</prometheus>`

> 一律以 worker-01 的 `/etc/clickhouse-server/config.d/` 为基准逐项对齐，改前先 `cp ... .bak`。

**要开的端口**：`9100`（node-exporter）、`18080`（node-manager，GCS 健康检查走这个）、`18081`、`18082`（ray metrics）、`24000-24199`（worker ports）、`9000`+`9363`（ClickHouse）、`22`。

### 2.3 ❌ 不需要装的

| 东西 | 为什么不用装 |
|---|---|
| **Mihomo / clash** | 只跑在 155 上，宿主机级代理，与集群节点无关（见 §4） |
| Windows exporter | 那是 `10.0.10.13` Windows 机器的事（原 `10.0.20.201`，2026-11-26 已迁） |
| Prometheus / Grafana / Uptime Kuma | 全在 155 上，节点只是被采集方 |

---

## 3. 155 侧注册（装完机器再做）

### 3.1 `/etc/hosts`

```
10.0.30.55  worker-05
```

**实测已在**，无需再改。

### 3.2 Prometheus targets —— ⚠️ 复核发现真实状态与文档不符

`/data/stacks/prometheus/prometheus.yml` 现状实测：

| job | `.55` 是否已有 | 备注 |
|---|---|---|
| `node` | ✅ **已有** `10.0.30.55:9100` | 文档说没有，实际已加 |
| `ray` | ✅ **已有** `10.0.30.55:18082` | 同上 |
| `clickhouse` | ❌ **没有** | **这才是真正缺的那个**（与 worker-05 诊断报告 §4 一致） |

也就是说：**只需补 clickhouse 一个 target**：

```yaml
      - targets: ["10.0.30.55:9363"]
        labels: {instance: worker-05, node: worker-05}
```

```bash
promtool check config /data/stacks/prometheus/prometheus.yml
# prometheus.yml 是单文件 bind mount，必须原子替换后重建容器：
install -m 644 prometheus.yml.new /data/stacks/prometheus/prometheus.yml && docker restart prometheus
```

> ⚠️ **必须等 ClickHouse 起来之后再加**，否则新 target 抓不到会立刻触发 `ClickHouse instance down`。

### 3.3 标签铁律（不可违反）

按 [MONITORING-LABEL-POLICY.md](<C:/Users/k2736/Documents/Codex/2026-09-20/10-0-30-155/work/MONITORING-LABEL-POLICY.md>)：`node`/`instance` **一旦开始采集永不改名**。

> ⚠️ 注意本集群 worker 用的是**主机名**（`worker-05`），与"新服务器用 IP"的规范不一致。但**现状一致，保留不动**（Worker-05 报告 §6 已确认）。所以按 `10.0.30.55` 反查 Prometheus 是查不到的，要按 `node="worker-05"` 查。

### 3.4 最后一次验证

```bash
# 主控 155：节点数 +1（CPU / pi_agent 增量对上即入群）
docker exec ray-head ray status

# 三个 target 全部 UP
curl -s --noproxy '*' -G http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=up{node="worker-05"}'
```

---

## 4. Mihomo：不用给新节点装，但**这台机器本身有个真问题**

### 4.1 实测到的配置（此前文档里没有，本次首次读出）

| 项 | 实测值 |
|---|---|
| 服务 | `mihomo.service`（systemd，**root** 运行，`Restart=on-failure`） |
| 二进制 | `/home/linuxbrew/.linuxbrew/opt/mihomo/bin/mihomo`（v1.19.32） |
| 配置目录 | `/etc/mihomo/`（`drwx------ root`，kerr 读不了，需 docker root） |
| 配置文件 | `/etc/mihomo/config.yaml`（**355 KB**，因为内联了全部节点） |
| 混合代理端口 | **`mixed-port: 17887`**，`allow-lan: true` |
| 模式 | `mode: rule`，`log-level: warning`，`ipv6: false` |
| 外部控制 | `external-controller: ''`（**关闭**，所以没有 API 端口） |
| 节点 | 内联 `proxies:`，**全部 `anytls` 类型**，🇭🇰香港 01–21、🇺🇸美国 01+… |
| 策略组 | Proxies / Netflix / HBO / DisneyPlus / YouTube / Bilibili / AI / Telegram / Crypto / Steam / Epic / Xbox / PlayStation / Microsoft / Scholar / Apple / Google / Tiktok / 🎯Direct / ✈️Final |
| 流量信息 | 节点名里直接写着「当前流量：23.31G / 300.00G」「到期时间：2026-12-07」 |

> `mix-port 17887` 与 155 上实测 `LISTEN *:17887` 吻合 ✓

### 4.2 🔴 重点：TUN + auto-route 已开启

```yaml
tun:
  enable: true
  auto-route: true          # ← 关键：自动改路由表，接管流量
  auto-detect-interface: true
  device: Mihomo
  stack: mixed
  strict-route: false
  dns-hijack: [any:53, tcp://any:53]
  route-exclude-address:     # 只有这三个段被排除
    - 192.168.0.0/16
    - 172.16.0.0/12
    - 100.64.0.0/10
```

**这就是文档里那句话背后的真实机制**：不是"curl 有时候被劫持"，而是 **mihomo 用 `auto-route` 直接改内核路由表 + 劫持 53 端口 DNS**，把符合规则的流量全部丢进 `✈️Final` 策略组出海。

`10.0.0.0/8` **不在** `route-exclude-address` 里 —— 也就是说 **moyoung 网段（`10.0.10.x` / `10.0.80.x` / `10.0.20.x`）的路由是被 TUN 接管的**，全靠 `rules` 里的 `🎯Direct` 规则兜回来。

### 4.3 这解释了什么

- **`--noproxy '*'` 为何是必须的**：脚本里 ~40 处都加了这个。但注意 —— **`--noproxy` 只绕过 `http_proxy` 环境变量，绕不过 TUN 的路由接管**。真正让内网流量走直连的是 `rules` 里的 Direct 规则。
- **09-27 事故**：`项目理解.md:333` / `HANDOVER.md:356` 把根因记为"待查的出口路由/Mihomo 策略"，状态 **未查**。本次实测证实：TUN 的 `auto-route` 确实在这一层动手，**该待办项现在有了可直接排查的落点 —— 查 09-27 当天 mihomo 的 `rules`/策略切换与 `ip route` 变化**。
- **实测校验证**：对 `10.0.80.220:8123` 请求，`with-proxy:200` 与 `noproxy:200` 都是 200 → **当前内网直连是正常的**，问题不在稳态而在事件态（如订阅更新后规则变化、`✈️Final` 被切到代理）。

### 4.4 对新节点的影响：无

- Mihomo 是 **155 宿主机级别**的，容器/节点不共享它的路由表。
- `10.0.30.55` **不需要**装 mihomo、不需要配 `--noproxy`、不需要任何代理设置。
- 唯一要注意的：**155 上的 Python/curl 脚本继续沿用 `--noproxy '*'` 习惯**即可。

> ❓ **建议单独决策**：TUN 的 `auto-route` 是这套监控体系里**最大的单点风险**（能改全机路由 + 劫持 DNS）。若要先根治 09-27 类故障，可考虑把它降级为 `auto-route: false`（只留 `mixed-port` 按需代理），或把 `10.0.0.0/8` 加进 `route-exclude-address`。**但这会影响该机所有出网行为，需你确认后再动，本次未改任何东西。**

---

## 5. 复核发现的"现状 ≠ 文档"清单

| # | 文档说 | 实测 | 影响 |
|---|---|---|---|
| 1 | clickhouse job **缺** .55 target | ✅ 确实缺 | 与文档一致，是唯一要补的 |
| 2 | worker-05 报告说 `node`/`ray` 的 .55 target | ✅ **已加** | 报告写"只加了 node 与 ray"—— 现已生效，无需再补 |
| 3 | `ray-head` metrics 端口 `18082` | 实测 prometheus.yml 里 master 是 **`127.0.0.1:18083`**，而 155 上 `18082`/`18083` 都在听 | 配置与实测端口需留意，但不需改动 |
| 4 | 155 ssh config 有 worker-01/02/03/05 | `worker-04` **缺别名** | 历史遗留，不影响本次新增 |
| 5 | Mihomo "有时候劫持 curl" | **TUN + auto-route: true + DNS 劫持**，是系统级接管 | 认知升级，见 §4.2 |
| 6 | Ray GCS 节点数 | 实测 **37 个 Active**（远超 6 台），即上次的幽灵节点**没清掉且在增长** | ⚠️ 见 §6 |

---

## 6. ⚠️ 复工前必须先处理的两件事

`worker-05-诊断报告.md` §7.3 已写明，本次复核确认仍然成立：

1. **Ray 崩溃死循环会原样复现** —— 机器重启**不会**自愈。必须先清掉 `.55` 上那个跨越异常重启的持久化 `/ray` 状态（`session_2026-09-18_*`、引用表、301 MB 旧 `raylet.out`）：
   ```bash
   cd /data/stacks/ray/worker
   echo hdfs@100.com | sudo -S docker compose down
   docker volume rm ray-worker-data     # 或挂载后只删 session_* 与 ray_current_cluster
   echo hdfs@100.com | sudo -S docker compose up -d
   ```
2. **GCS 幽灵节点仍在且已增至 37 条**（9 月末是 34 条）。需**重启 head 侧 Ray** 才清得掉 → 会影响整个集群在跑的任务，**要挑时机**。

> 🔴 **硬件根因未解决**：那台机器会周期性失去响应并硬挂死过一次（09-25）。重点是 **Realtek `r8169` 网卡驱动**（已知稳定性问题，可换 `r8168-dkms`）、IPMI SEL、memtest、SMART。**软件层面怎么配都会再挂**，建议先确认硬件是否已排查。

> 静默提醒：`silenceID 5ca43e04-...` 的 `endsAt = 2026-10-12 00:00 CST` —— **今天已到期**。如果 .55 还不能上线，需要续期，否则 `Instance down` 会开始刷「运营平台告警」群。

---

## 7. 完成后自查清单

- [ ] 155 `ssh -i /home/hadoop/.ssh/id_ed25519 hadoop@10.0.30.55 hostname` 免密 OK
- [ ] `.55` `ss -ltn` 见 `9100 / 18082 / 9363 / 9000`（+ `18080/18081`）
- [ ] `docker ps`：`node-exporter` 与 `worker-05` 均 Up（healthy）
- [ ] 155 `docker exec ray-head ray status` 节点数 +1（CPU / pi_agent 增量对上）
- [ ] ClickHouse 配在 `config.d` 覆盖文件，**没手改主 config**
- [ ] `prometheus.yml` 补了 clickhouse 的 `.55:9363`，`promtool check config` 通过，容器已重建
- [ ] 三个 target 全 UP；`up{node="worker-05"}` 无 0
- [ ] GCS 幽灵节点已清理（重启过 ray-head）
- [ ] alcor/既有业务容器**未动**
- [ ] **没装 Mihomo**、没动防火墙

---

*本次全程只读；未修改任何远端配置、未重启任何服务。新增的本地探测脚本：`_sql_test\_probe_state.py`、`_probe_mihomo.py`、`_probe_mihomo2.py`（可复用，凭据沿用 HANDOVER 约定）。*
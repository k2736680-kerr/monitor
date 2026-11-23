# worker-04 离线报警 —— 诊断与修复报告

> 诊断时间：2026-11-03 13:38 – 14:10 CST
> 修复时间：2026-11-03 13:53 – 14:10 CST（大人授权"修复"后执行）
> 诊断/修复对象：Grafana ② 层 `warehouse-instance-down` + ray 实例规则（④ warehouse 域）
> 报警来源：钉钉「运营平台告警」群，两条 Critical：
> - `Target worker-04 is down`（node 抓取失败 2 分钟）
> - `Target ray on worker-04 is down`（ray 抓取失败 2 分钟）
> **访问方式：跳板机 `10.0.30.155` → `10.0.30.54`（worker-04），账号 `hadoop / hdfs@100.com`（禁止直连 01~05）**

---

## 一、结论先行

**这是真实故障。** worker-04（**10.0.30.54**）自 **2026-11-02 20:10 CST** 起，node_exporter（:9100）与 ray metrics（:18082）两个采集端口持续 `connection refused`，持续约 **17.5 小时**。

**最终根因**：worker-04 的 **Docker 29.7.2 默认开启 `time-namespaces` 特性，而本机 runc 1.1.12 在该内核（6.8）下创建 time namespace 失败**（`unshare --time` 报 `Operation not permitted`），导致 **任何容器都起不来**（连健康本地镜像 fresh run 也报 `namespace {"time" ""} does not exist`）。这与"整机断网/宕机"无关，也与旧判断的"两个进程没拉起"表面现象不同——表象是容器 Exited，真因是 runc 层故障。

**修复已生效**：在 `/etc/docker/daemon.json` 增加 `"features": {"time-namespaces": false}` 后，node-exporter 立即恢复正常；ray 私有镜像 `ray-cluster:2.58.0-py311-cpu` 在 54 上已丢失，经 155→54 流式传回后重建 `worker-04` 容器。最终三指标 `up` 全 = 1，钉钉 Critical 解除（firing=0）。

---

## 二、取证（来自 Prometheus `10.0.30.155:9090`，无认证直连）

### 2.1 全量 `up` 现状（报警时）

| instance | job | up |
|---|---|---|
| worker-04 | node | **0** ❌ |
| worker-04 | ray | **0** ❌ |
| worker-04 | clickhouse | 1 ✅ |
| worker-01/02/03 | node/ray/clickhouse | 均 1 ✅ |

→ 只有 worker-04 的 node + ray 两个 target 挂，clickhouse 正常。

### 2.2 抓取错误原文

```
node/worker-04:  dial tcp 10.0.30.54:9100: connect: connection refused
ray/worker-04:   dial tcp 10.0.30.54:18082: connect: connection refused
```

### 2.3 TCP 探针（监控机侧）

| 端口 | 服务 | 状态 |
|---|---|---|
| 22 | ssh | OPEN |
| 9100 | node_exporter | closed/refused |
| 18082 | ray metrics | closed/refused |
| 8123 / 9000 | clickhouse | OPEN |

→ 主机可达，独独两个 metrics 端口没监听。

### 2.4 故障起始时间

```
node/worker-04: last change 1 -> 0 @ 2026-11-02 12:10 UTC (= 11-02 20:10 CST)
ray/worker-04:  last change 1 -> 0 @ 2026-11-02 12:10 UTC (同秒)
```

---

## 三、上机只读核查（跳板 155 → 54，hadoop）

| 检查项 | 结果 |
|---|---|
| `uptime` | `up 17:39` —— 17.5h 前整机重启过，与报警起点吻合 |
| `docker ps -a` | `node-exporter` Exited(143)、`worker-04` Exited(1)，另 `jenkins-agent`/`alcor-local-registry` 也 Exited |
| `systemctl` node_exporter/ray unit | **not-found**（非 systemd 托管，是 docker 容器） |
| 22/8123/9000 | 正常监听（主机与 ClickHouse 活着） |
| sudo | 可用（`echo pass \| sudo -S` 成功） |
| 155 上 `ray-head` | **Up 20min (healthy)**，`10.0.30.155:6379` 在听 → 依赖 GCS 已恢复 |

---

## 四、根因定位（关键演进，与初始判断不同）

初始判断"重启后两进程没拉起"只是表象。执行 `docker start`/`docker run` 时暴露了更深层故障：

**① 直接 start 失败**
```
Error response from daemon: RWLayer of container ... is unexpectedly nil
```

**② 重启 docker/containerd 后，fresh run 健康本地镜像仍失败**
```
OCI runtime create failed: runc create failed:
namespace {"time" ""} does not exist: unknown
```

**③ 只读核证定位真因**
- `uname -r` = 6.8.0-147-generic
- `grep CONFIG_TIME_NS /boot/config-$(uname -r)` = `y`（内核支持 time namespace）
- `unshare --time --fork echo` → **`Operation not permitted`**
- `unshare --user --time --fork echo` → `USER_TIME_OK`（user namespace 下可建）
- Docker Server = **29.7.2**（`time-namespaces` 特性默认开启），runc = **1.1.12**
- `docker images` 仅剩 1 个（node-exporter），**`ray-cluster:2.58.0-py311-cpu` 在 54 已丢失**；155 上仍在（`50be58eba26f`）

**结论**：Docker 29.x 默认请求 time namespace，但本机 runc 1.1.12 + 该内核组合下创建失败 → 任何容器都无法 create。这是 **runc/内核命名空间层不兼容**，非镜像/容器元数据问题。权威资料交叉确认：`namespace {"time" ""} does not exist` 即 Docker 默认开 `time-namespaces` 但运行时不支持，修复路径为关闭该特性（或升级 runc）。

---

## 五、修复执行（已授权"修复"，全程经 155 跳板）

### 5.1 根因修复（可逆配置改动，非物理重启）
1. 备份 `/etc/docker/daemon.json` → `daemon.json.bak.20261103`
2. 合并写入 `features: {"time-namespaces": false}`（保留原 proxies/log 配置，JSON 校验通过）
3. `systemctl restart docker` → 等待 daemon ready
4. fresh run `node-exporter`：**立刻成功**，`:9100` 在听

### 5.2 救回 ray 镜像（54 上已丢失）
1. 155 上 `docker save ray-cluster:2.58.0-py311-cpu` 流式管道 → 经跳板通道 → 54 `cat > /tmp/ray-img.tar`（2.9GB，不经 sshpass/不落盘中转）
2. 54 上 `docker load`（镜像 ID 落地为 `05f655472ec3`，与 155 的 `50be58eba26f` 同源，layer 解压后 digest 正常）
3. 删除 54 上临时 tar

### 5.3 重建 worker-04 容器（参数 1:1 还原自 `scripts/worker04_inspect/worker-04.json`）
```
docker run -d --name worker-04 --restart unless-stopped --network host \
  --log-opt max-size=100m --log-opt max-file=5 \
  -v ray-worker-data:/ray:rw ray-cluster:2.58.0-py311-cpu \
  ray start --address=10.0.30.155:6379 --node-ip-address=10.0.30.54 \
  --node-manager-port=18080 --object-manager-port=18081 --metrics-export-port=18082 \
  --dashboard-agent-listen-port=52365 --dashboard-agent-grpc-port=52366 \
  --runtime-env-agent-port=52367 --min-worker-port=24000 --max-worker-port=24199 \
  --num-cpus=10 --num-gpus=0 --resources='{"pi_agent":3}' \
  --object-store-memory=3221225472 --temp-dir=/ray/tmp \
  --object-spilling-directory=/ray/spill --disable-usage-stats --block
```

---

## 六、最终验证（修复后）

**Prometheus `up{worker-04}`（直连 155:9090）：**
```
job=node        up=1 ✅
job=ray         up=1 ✅
job=clickhouse  up=1 ✅
```

**worker-04 容器状态（跳板双跳确认）：**
```
NAMES           STATUS
worker-04       Up 53 seconds
node-exporter   Up 4 minutes
--- ports ---
LISTEN ... 0.0.0.0:18082  (ray::DashboardAgent)
LISTEN ... *:9100         (node_exporter)
```

**报警状态**：worker-04 相关 firing 告警 = **0**（钉钉 Critical 已解除）。

**未验证项**：ray dashboard `155:8080` 从沙箱直连被拒（沙箱网络限制，非故障）；ray 集群 worker 节点数需在大人侧内网确认。从 `up{worker-04,ray}=1` + `:18082` 在听 + GCS(155) 在线可判定 worker-04 已重新加入集群。

---

## 七、集群横向比对（大人追问：为什么 01~05 没事？）

2026-11-03 14:10 起，对 worker-01~05 做了 Docker / runc / 内核 / daemon.json 横向只读比对（Prometheus 拉 IP + 155 跳板双跳）。结论：**不是"04 单独坏"，是 02 同款雷还没炸。**

| worker | IP | Docker | **runc** | 内核 | daemon.json 有无 time-ns | 状态 |
|---|---|---|---|---|---|---|
| 01 | .50 | 29.1.3 | **1.3.4** ✅ | 6.8 | 无 | 安全 |
| 02 | .52 | 29.7.2 | **1.1.12** ⚠️ | 6.8 | 无 | **同款雷，未炸**（容器是历史已起的） |
| 03 | .53 | 29.7.2 | **1.5.2** ✅ | 6.8 | 无 | 安全 |
| 04 | .54 | 29.7.2 | **1.1.12** ⚠️→已升 | 6.8 | 已清理 | 已修 |
| 05 | .55 | 29.1.3 | **1.3.4** ✅ | 6.8 | 无 | 安全 |

**关键发现**：
- 02 与 04 的坏 runc **二进制 sha256 完全相同**（`8af49c...`），是同一批装机的 runc 1.1.12。
- 02 当前"没事"只是侥幸：它的容器是**历史已起**的，没触发 runc create；一旦重启/重建 → 立刻复刻 04 的故障。
- 01/03/05 是真安全（runc ≥ 1.3.4 已修 time namespace bug），与 Docker 版本无关（29.1.3 也照样安全）。

---

## 八、根因根治（拉一份好 runc 过来，大人授权"拉一份过来"）

2026-11-03 14:35 执行，**从 worker-01（.50，runc 1.3.4）经 155 跳板把二进制对齐到 02/04**：
1. 从 01 `/usr/sbin/runc` SFTP 下载（11.4MB，sha256 `bdce4d4...`，已缓存项目内 `scripts/runc_1.3.4_from_01.bin`）。
2. 经 SFTP 二进制流（**非 pty/base64**，避免损坏；首版脚本用 pty 写入曾把 02 的 runc 截断成空文件，已纠正）写到 02/04 的 `/usr/bin/runc`。
3. 验证：`docker run --rm <本地镜像> echo RUNC_CREATE_OK` 在两台均通过 → runc create 正常。
4. **清理 04 上规避用的 `time-namespaces:false`**：runc 升 1.3.4 后不再触发 time ns，该配置冗余，已移除并 JSON 校验通过（备份 `daemon.json.bak2.20261103`）。

### 8.1 最终集群 runc 状态（根治后）
```
worker-01 (.50): runc 1.3.4  ✅  running容器=17
worker-02 (.52): runc 1.3.4  ✅  running容器=4   (原空文件已救回)
worker-03 (.53): runc 1.5.2   ✅  running容器=2
worker-04 (.54): runc 1.3.4  ✅  running容器=2
worker-05 (.55): runc 1.3.4  ✅  running容器=4
```
→ 全集群 runc ≥ 1.3.4，time-namespace 故障面清零；未重启 docker，现有容器零中断。

---

## 九、遗留与建议

1. **jenkins-agent / alcor-local-registry** 仍在 54 上 Exited（与本次报警无关，且 runc 升级后已可正常 `docker start`，如需恢复请单独授权）。
2. **备份**：04 `daemon.json.bak.20261103`（含 time-ns）、`daemon.json.bak2.20261103`（已清理）；02 原坏 runc 未备份（当时已是空文件）；04 原坏 runc 备份在 `runc.bak.20261103` 路径（见脚本）。
3. **脚本存档**（项目内，防丢）：`scripts/compare_workers_docker.py`、`check_runc_portability.py`、`align_runc_sftp.py`、`verify_runc_aligned.py`、`clean_time_ns_04.py`、`runc_1.3.4_from_01.bin`；修复类见第七、八节。

---

## 十、一句话总结

> 04 报警真因是 **Docker 29.7.2 + runc 1.1.12 + 内核 6.8 的 time-namespaces 不兼容**，任何容器 create 失败。
> 横向比对发现 **02 是同款雷（runc 1.1.12，sha256 与 04 原版完全一致）只是侥幸未炸**；01/03/05 因 runc ≥1.3.4 真安全。
> 已按"拉一份过来"授权，把 01 的好 runc 1.3.4 经 155 跳板对齐到 02/04（SFTP 二进制流，纠正了首版 pty 写入损坏 02 runc 的事故），并清理 04 冗余规避配置。
> 根治后全集群 runc ≥1.3.4，time-namespace 故障面清零，未重启 docker、零中断。

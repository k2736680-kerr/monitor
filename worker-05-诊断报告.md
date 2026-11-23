# worker-05 (10.0.30.55) 故障诊断报告

- 诊断时间：2026-09-28 13:5x CST（05:5x UTC）
- 诊断方式：只读排查（未重启、未修改任何服务或配置）
- 结论一句话：**worker-05 的 Ray 容器在崩溃重启死循环，但这是"症状"；根因是这台机器本身会周期性失去响应，并在 09-25 发生过一次整机硬挂死（需强制断电恢复）。**

---

## 1. 现象

### 1.1 监控层面（Prometheus `up`）

```
09-25 00:00 UTC  up=1
09-25 15:10 UTC  up=0     ← 开始失联
09-28 02:55 UTC  up=1     ← 恢复
之后持续抖动：03:35↓ 03:40↑ 04:20↓ 04:25↑ 04:45↓ 05:00↑ 05:15↓ 05:20↑ ...
```

按小时统计抓取失败次数（1 分钟粒度）：

| 时段 (UTC) | worker-05 失败抓取 | worker-01（对照） |
|---|---:|---:|
| 03:00 | **49** | 0 |
| 04:00 | **10** | 0 |
| 05:00 | **20** | 0 |
| 06:00 | **9** | 0 |

**约 20% 的抓取失败，而同类 worker 为 0。**

### 1.2 关键：`node` 与 `ray` 是同步抖动的

| 对比项 | 结果 |
|---|---|
| `up{job="node"}`（node-exporter，容器 0 重启、极稳定） | 也在抖 |
| `up{job="ray"}` | 也在抖 |
| 181 个采样点中两者状态一致 | **165 个** |

`node-exporter` 容器本身没有任何重启，却同样抓不到 → **说明不是某个容器的问题，而是整台主机周期性不可达。**

### 1.3 主机侧

- SSH（22 端口）也会超时——实测连续探测：第 1 次 **FAIL**，第 2 次 OK。
- `docker ps`：`worker-05` 容器 **Up 9 minutes**，`RestartCount=31`（诊断中又增至 34）。

---

## 2. 09-25 那次不是"网络隔离"，是整机硬挂死

`journalctl --list-boots`：

```
IDX  FIRST ENTRY              LAST ENTRY
 -2  Fri 2026-09-18 08:27:09  Fri 2026-09-25 15:05:01   ← 日志在此戛然而止
 -1  Mon 2026-09-28 02:40:20  Mon 2026-09-28 02:47:26   ← 仅 7 分钟
  0  Mon 2026-09-28 02:47:50  Mon 2026-09-28 05:55:48   ← 当前
```

**boot -2 的最后 40 行日志全是正常的 cron / sysstat 记录，然后瞬间中断：**

```
Sep 25 15:00:19 systemd[1]: Finished sysstat-collect.service
Sep 25 15:05:01 CRON[3592429]: (root) CMD (command -v debian-sa1 > /dev/null && debian-sa1 1 1)
Sep 25 15:05:01 CRON[3592428]: pam_unix(cron:session): session closed for user root
（之后没有任何日志）
```

**没有任何关机、panic、OOM、热保护或硬件报错记录。**

- 正常关机会有 `Stopping...` / `systemd-shutdown` 系列日志 → 没有。
- 因此判定为**整机瞬时死亡**（硬挂死 / 断电 / hypervisor 冻结），而非"网络不通"或"服务停止"。

> 这一点纠正了最初"宕机 2.5 天"的描述：主机确实是挂死了约 2.5 天（09-25 15:05 → 09-28 02:40），期间无法自愈，需人工强制恢复。

**恢复过程**：09-28 02:40:20 有人强制上电（boot -1，仅 7 分钟），02:47:50 再次正常重启（boot 0），内核由 `6.8.0-139` 升到 `6.8.0-142`。

---

## 3. Ray 容器崩溃死循环的真正原因

### 3.1 raylet 的致命日志（`raylet.32.err` / `raylet.33.err`）

```
[2026-09-28 13:39:06,162 C 41 41] (raylet) node_manager.cc:965: [Timeout]
Exiting because this node manager has mistakenly been marked as dead by the GCS:
GCS failed to check the health of this node for 5 times.
This is likely because the machine or raylet has become overloaded.

*** StackTrace ***
 ray::raylet::NodeManager::NodeRemoved()
 ray::gcs::NodeInfoAccessor::HandleNotification()
```

**因果链**：

```
主机周期性无响应
   → GCS(10.0.30.155) 对 worker-05 的健康检查连续 5 次超时
   → GCS 把该节点标记为 dead，并下发 NodeRemoved 通知
   → raylet 主动 exit code=1（避免脑裂）
   → compose 里 restart: unless-stopped 自动拉起
   → 重新注册 → 约 5 分钟后又被打死 …… 循环
```

今日崩溃次数：`raylet.1.err` ~ `raylet.34.err`，**34 次**。

### 3.2 已排除的原因

| 怀疑项 | 实测 | 结论 |
|---|---|---|
| 网络 / 防火墙 | `.55→.155:6379` 6/6 OK；`.155→.55` 的 18080/18081/18082/52365/52366/52367/9100/9363/9000/22 **全部 OK**；ping 0% 丢包 | ❌ 不是 |
| 入站被挡 | 18080 等端口从 155 可达（GCS 健康检查走这个） | ❌ 不是 |
| OOM | `OOMKilled=false`；cgroup `oom_kill 0`；内存可用 86% | ❌ 不是 |
| 磁盘满 | `/` 430G 用 8%（379G 可用）；`/ray` 正常 | ❌ 不是 |
| CPU 过载 | load 0.53/0.58/0.62；CPU 使用率 4.65% | ❌ 不是 |
| NIC 计数错误 | `enp3s0` RX/TX errors=0 drops=0 | ⚠️ 计数干净，但链路仍会无响应 |
| 配置错误 | 与 worker-01~04 同构；对照 worker 的 RestartCount 全为 **0** | ❌ 不是配置差异 |

### 3.3 附带发现：Ray 内部状态已脏

1. **runtime_env 引用计数损坏**（`runtime_env_agent.err`）：
   ```
   ValueError: {"working_dir": "gcs://_ray_pkg_96078de5a0c26df8.zip"}
   cannot decrement reference since the reference count is 0
   ```
   配合 raylet 反复报 `worker_pool.cc:1903: Delete runtime env failed`。

2. **持久化 `/ray` 卷里是 09-18 的旧 session**：`session_2026-09-18_11-43-29`，内含 **178 个** `runtime_env_setup-*.log`、一个 **301 MB** 的旧 `raylet.out`。该状态跨越了硬挂死与强制重启。

3. **GCS 节点表被污染**：`/nodes?view=summary` 共 **40 条，其中 34 条 `ip=None` 的幽灵节点**——数量与 34 次崩溃重启完全吻合。

4. **PSI I/O 压力偏高**：worker-05 `io_stalled` ≈ 0.0228 vs worker-01 ≈ 0.0051（约 4.5 倍，但绝对值都低）。

---

## 4. 影响评估

| 影响 | 说明 |
|---|---|
| **worker-05 实际不可用** | 每 ~5 分钟被 GCS 判死一次，任何调度到它上面的 Ray 任务都会被中断 |
| **污染 Ray 集群** | GCS 已积累 34 个幽灵节点并持续增长，长期会拖累主控调度 |
| **监控噪声** | 约 20% 抓取失败，`Instance down` 类告警会反复触发/恢复 |
| **ClickHouse 无监控** | **`prometheus.yml` 的 `clickhouse` job 只有 master + worker-01~04，没有 worker-05**（SOP §4 要求 3 个 target，实际只加了 node 与 ray 两个）。ClickHouse 本身在跑（26.6.1.1193，:9363/:9000/:8123 均在监听），但若它挂掉，`warehouse-clickhouse-down` 不会为 worker-05 报警 |
| 业务容器 | `.55` 上 alcor 等业务容器**未受影响、未改动** |

---

## 5. 处置建议（按优先级）

### P0 — 机器本身的稳定性（真正的根因）
worker-05 会周期性失去响应且硬挂死过一次。建议在**物理/IPMI 层面**排查，这已超出监控与软件配置范畴：
- 查看 IPMI/BMC 事件日志（`ipmitool sel list`）是否有电源、温度、内存 ECC 记录
- 内存检测（memtest）、磁盘 SMART、电源与供电
- 该机为 Realtek `r8169`（RTL8168h/8111h）网卡——此驱动有已知稳定性问题，值得重点怀疑；可考虑换用 `r8168-dkms` 驱动或更换网卡验证
- 检查 BIOS / 固件、以及宿主 hypervisor（内核命令行含 `kvm.ignore_msrs=1`）侧日志

### P1 — 清理 Ray 脏状态（缓解死循环与幽灵节点）
在**征得同意后**执行（`.55`，hadoop 账号）：
```bash
cd /data/stacks/ray/worker
echo hdfs@100.com | sudo -S docker compose down
# 清掉跨越异常重启的持久化 Ray 状态（session/引用表/301MB 旧日志）
docker volume rm ray-worker-data        # 或挂载后只删 session_* 与 ray_current_cluster
echo hdfs@100.com | sudo -S docker compose up -d
```
> 同时重启 head 侧 Ray（`docker restart ray-head`）可清掉 GCS 中的 34 个幽灵节点。**需确认时机**，因为会影响整个 Ray 集群上正在运行的任务。

### P2 — 补上 ClickHouse 监控（低风险，收益明确）
在 `prometheus.yml` 的 `clickhouse` job 补一个 target（与其它 worker 同构）：
```yaml
      - targets: ["10.0.30.55:9363"]
        labels: {instance: worker-05, node: worker-05}
```
改完重载 Prometheus 配置。

### P3 — 提高对抖动节点的容忍度（可选）
若短期无法根治硬件，可调大 Ray 的健康检查容忍度，避免瞬时抖动直接判死：
```
RAY_gcs_server_health_check_failure_threshold / RAY_gcs_server_health_check_timeout
```
> 注意：这只是**掩盖症状**，会延长真正故障时的发现时间，不建议作为长期方案。

---

## 6. 附：诊断中确立的几个事实（可复用）

- worker-05 = `10.0.30.55`，账号 `hadoop` / `hdfs@100.com`；kerr 无免密，需借 `ray-cluster:2.58.0-py311-analysis` 镜像 + `--user root` 挂载 `/home/hadoop/.ssh` 代理 SSH。
- 该镜像默认 `USER ray`，不加 `--user root` 会读不到 `/home/hadoop/.ssh`（Permission denied）。
- 复杂嵌套引号必须写成本地 `.sh` 上传执行（SOP 已警告，本次再次踩到）。
- `node`/`instance` 标签在这批 worker 上用的是**主机名**（`worker-05`），与 `MONITORING-LABEL-POLICY.md` 里"node/instance 用 IP"的规定不一致；按不可变标签政策，现状应保留、不再改动，但需知晓（所以按 `10.0.30.55` 查 Prometheus 是查不到的）。
- 容器日志时间是 **CST（UTC+8）**（compose 设了 `TZ: Asia/Shanghai`），与 Prometheus 的 UTC 差 8 小时，对照时注意。

---

## 7. 处置决定（2026-09-28）

**决定：先把 worker-05 关机，国庆假期后再排查硬件。**

### 7.1 关机前已核实（可安全停）

| 项目 | 状态 | 结论 |
|---|---|---|
| Ray 负载 | `loadMetricsReport` CPU `0.0/50.0`、piAgent `0.0/15.0` | **零负载**，无任务会被打断 |
| ClickHouse | 独立实例，`/var/lib/clickhouse` 1.9G 且 `data/` 下**只有 `system`、无用户表**，TCP 连接 0 | 停掉无数据风险 |
| Alcor 设备农场代理 | `alcor-device-host-agent.service` active（`/opt/alcor-device-farm/bin/device-host-agent`） | 业务服务，**已确认可以停** |
| 因"无数据"误报的规则 | 所有涉及 node 的规则 `noDataState=OK` | 不会误报 |

> 补充：Alcor 代理正在持续报连接到主控失败——
> `Post http://10.0.80.220:18182/.../commands/claims: connection reset by peer / timed out`，
> 这是主机网络不稳定的又一旁证。

### 7.2 已建静默（关键）

**关机不会让告警停止，反而会触发告警**：Prometheus 主动抓取，机器一关就抓不到 → `up=0` →
`Instance down`（`up{job=~"node|ray"} == bool 0`，`for=5m`）成立 → 发往**运营平台告警**群并反复重发。

因此已创建静默：

```
silenceID : 5ca43e04-da1c-4a1b-9dd9-93ca5601d6a4
matcher   : instance = "worker-05"        (isEqual, 非正则)
state     : active
endsAt    : 2026-10-11T16:00:00Z  =  2026-10-12 00:00 CST（国庆后再留几天缓冲）
comment   : worker-05(10.0.30.55)计划关机做硬件排查，国庆后再处理；期间预期离线，免刷群
```

> 静默到期自动失效，无需手动清理；若排查延期，需续期。
> 注：`ClickHouse instance down` **不会**为 worker-05 报警（该节点没有 clickhouse target），所以只靠静默覆盖 `Instance down` 即可。

### 7.3 复工时注意

1. **Ray 崩溃死循环会原样复现**——除非先清掉 `.55` 上那个跨越异常重启的持久化 `/ray` 状态（见 §5 P1）。机器重启不会自愈。
2. **GCS 里那 34 个幽灵节点仍会留着**，需重启 head 侧 Ray 才清得掉。
3. **ClickHouse 监控 target 仍是缺的**（§4），且**必须等机器起来之后再加**——否则新加的 target 抓不到会立刻触发 `ClickHouse instance down`。
4. 排查硬件时重点：IPMI SEL、memtest、SMART、Realtek `r8169` 网卡驱动。
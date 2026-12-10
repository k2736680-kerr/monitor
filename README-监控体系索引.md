# 监控项目 · 体系索引（目录文档）

> 维护日期：2026-11-03
> 本目录是魔样（moyoung）基础设施的**监控告警体系 + 宝塔集群运维**两条工作线的本地文档根。
> 本文档是**导航与核验结论**，所有细节都在它指向的各子文档里，不要在一个文档里记所有内容（会记不下、压缩时也易丢）。

---

## 0. 这个目录在管什么（一句话）

- **监控告警体系**：把六台机器 + 业务服务的"故障/异常"用钉钉推出来，并持续压噪声。
- **宝塔集群运维**：维护 `10.0.30.155`（主面板）+ `50/52/53/54/55`（worker）六台机器的面板/下载/代理/入侵检测。

当前两条线**均已跑通、无活故障**。最新一次全量核验见 §4。

---

## 1. 架构总览（四层告警 + 宝塔集群）

### 1.1 四层告警来源（`项目理解.md` 最权威，已含 2026-10-29/30 已确认答案）

| 层 | 定位 | 组件 | 噪声特征 |
|---|---|---|---|
| ① HyperDX | 日志监控（噪声最大） | HyperDX + OTel Collector + ClickHouse + MongoDB | 阈值=1条即告警 |
| ② Grafana | 偏硬件资源（CPU/内存/磁盘/离线） | Prometheus + Grafana Unified Alerting | 规则覆盖面误报 |
| ├ 生产 `prod-*` | 仅 10.0.10.200 / 10.0.10.3 | 同上 | → 魔样生产告警群 |
| └ 非生产 `moyoung-*` | 10.0.80.220 / 10.0.10.13 | 同上 | → 魔样集群告警群 |
| ③ Uptime Kuma | 生产服务拨测（20 项，活跃 17） | Uptime Kuma @ `uptime.moyoung.com`（阿里云） | 链路抖动自动恢复 |
| ④ warehouse | 计算集群（Ray/CH/node）监控 | 同 ②③，按 cluster/job 区分 | — |

> 关键区分：**"日志报一次 error" ≠ "服务有问题"**——这是 HyperDX 噪声的本质，也是优化主战场。

### 1.2 宝塔集群（六台机器）

| 角色 | 主机名 | IP |
|---|---|---|
| 主节点/面板中心 | nuc | `10.0.30.155` |
| worker-01 | worker-01 | `10.0.30.2` |
| worker-02 | worker-02 | `10.0.30.3` |
| worker-03 | worker-03 | `10.0.30.4` |
| worker-04 | worker-04 | `10.0.30.5` |
| worker-05 | worker-05 | `10.0.30.6` |
| worker-06 | worker-06 | `10.0.30.7`（原 `10.0.30.171`，2026-12-07 已切） |

> IP 改造计划（01~05 待切）：`.50→.2` `.52→.3` `.53→.4` `.54→.5` `.55→.6`；master `.155` 不动。详见 bot memory/warehouse-ip-rollout-plan.md。


---

## 2. 文档地图（本目录根下）

> 全部为 Markdown/文本；脚本类见 §3。

### 2.1 总纲与交接

| 文档 | 内容 | 何时读 |
|---|---|---|
| **[项目理解.md](项目理解.md)** | 四层模型、环境部署、资产分布、标签铁律、噪声量化、告警渠道总表、已确认答案（钉钉登录/OAuth/头像/PG告警等）、操作红线 | **新对话先读这篇** |
| **[交接文档-宝塔集群运维.md](交接文档-宝塔集群运维.md)** | 六台机器清单、账号/口令/API Key、已完成工作、运维坑、自检命令 | 接手宝塔面板/集群时读 |
| **[交接文档-核验记录.md](交接文档-核验记录.md)** | 对上篇交接文档的实测核验（三轮：11-02 首轮 / 11-03 09:40 复检 / 11-03 10:20 修复执行），含 4 处待回写修订 | 想知道"文档哪些还准、哪些已过时"时读 |

### 2.2 诊断 / 实施记录（按主题）

| 文档 | 主题 | 结论要点 |
|---|---|---|
| **[155-mihomo代理故障-诊断报告.md](155-mihomo代理故障-诊断报告.md)** | 155 上 mihomo 代理报错 | 根因：订阅前两个是"账单信息"伪节点 + 流量 300.09G>300G 超限被机场拒连；bt.cn 走 DIRECT 不受影响。需续费/换真节点 |
| **[mihomo全网部署-实施记录.md](mihomo全网部署-实施记录.md)** | 5 台 worker 的 mihomo 部署与修复 | 架构：节点→TUN→155:17887→IPRoyal-DE 出海；根因是 `proxies` 缺真出口；5 台 config 现已一致。**明文凭据建议轮换** |
| **[55重装后重新接入-集群-实施记录.md](55重装后重新接入-集群-实施记录.md)** | worker-05 重装后接入仓库集群 | 全齐并验证：免密、Docker/CH/Ray/node-exporter、155 侧 prometheus 注册、Ray 幽灵节点清零（44→6）。**55 未装 mihomo（刻意，它是"药"不是"病"）** |
| **[worker-05-诊断报告.md](worker-05-诊断报告.md)** | worker-05 反复离线/崩溃死循环 | 根因是**硬件周期性失响应+09-25 整机硬挂死**；Ray 容器崩溃死循环只是症状。硬件根因未解决（Realtek r8169 网卡）。已关机+建静默待硬件排查 |
| **[周末uptime报警-诊断报告.md](周末uptime报警-诊断报告.md)** | 周末 uptime 一直报警 | 迁移成功（新站 `uptime.moyoung.com` 活的）；"一直报"来自 155 残留旧实例 + 新站页面死链（⚠️ 死链结论已被推翻：11-03 大人实测线上 `dingding.js` 已全用新域名，旧 155:3007 仅存 9 月 `.bak`） |
| **[周末uptime报警-修复报告.md](周末uptime报警-修复报告.md)** | 上述报警的修复 | 真凶是 Grafana `Instance down` 规则用了 `== bool 0` 在 instant 查询下每分钟抖 → 648 条假告警；已去 bool + for 提 10m；清残留容器；探针重指向新站；补 `uptime-probe-down` 元告警。（⚠️ 报告末"钉钉旧 3007 死链需手动改"已不成立：10-19 已改新域名，线上已 200） |
| **[地址不显示-诊断报告.md](地址不显示-诊断报告.md)** | monitor-overview 页面部分地址"不显示" | 非 bug：push 类型无 URL 显示 `—`；根因是分组归属缺失 + monitor 28 删除残留。已于 09-29 修复并清零外键违规 |
| **[宝塔云端连接失败-诊断报告.md](宝塔云端连接失败-诊断报告.md)** | 宝塔面板"连接云端服务器失败" | 53/54 的 BT-Panel 进程被带 `http_proxy=127.0.0.1:7897` 的安装脚本拉起，该代理已死 → 所有出网卡死。非网络/非 mihomo 问题 |
| **[新增IP接入集群-实施方案.md](新增IP接入集群-实施方案.md)** | 新增 worker 到 Ray 集群要装什么 | 3 样：免密、Ray worker 栈（含 node-exporter）、ClickHouse + 155 侧注册；**不装 mihomo**。实测复核 mihomo TUN auto-route 是 09-27 断路候选 |
| **[新站描述-替换文案.txt](新站描述-替换文案.txt)** | 待部署交付物 | 新站状态页 Description 整段替换文案（旧 155 地址→`uptime.moyoung.com`）。**尚未改，需手动登录新站后台改** |

---

## 3. 脚本与代码资产（本目录根下）

> 这些 `.py` 是可复用修复/探测工具，与主文档 §9（钉钉登录/OAuth头像/Grafana告警修复）强相关，**非脏数据，保留**。
> 临时验证脚本（`_*.py/_*.sh`）与历史快照 JSON/DB 已移至 **`_archive_20261103/`**（可逆，不删除）。

| 类别 | 文件 | 用途 |
|---|---|---|
| Grafana 告警/路由修复 | `fix-alerts-20261029.py`、`verify-routing-20261029.py`、`e2e-route-test-20261029.py`、`test-receiver*.py` | 补 PG/MySQL 宕机告警、修 `== bool 0` 回归、端到端验证钉钉路由 |
| 钉钉 OAuth / 头像 | `check-dingtalk*.py`、`check-oidc-logs-20261029.py`、`check-avatar-keys-20261030.py`、`check-remote-avatar-20261030.py`、`deploy-avatar-20261030.py`、`redeploy-avatar-20261030.py`、`flush-grafana-avatar-20261030.py`、`scout*-avatar-20261030.py`、`find-*-20261030.py`、`extract-profile-src-20261030.py`、`locate-ui-chunks-20261030.py`、`hide-personal-dingid-20261030.py`、`verify-hide-dingid-20261030.py`、`fix-login-label-20261030.py`、`grep-profile-login-20261030.py` | 2026-10-29/30 钉钉登录桥、Grafana 头像、隐藏钉钉 ID 全套工具 |
| DB / 配置探查 | `inspect-db*.py`、`find-enckey-20261029.py`、`find-secretkey-20261029.py`、`find-sqlite-20261030.py`、`decrypt-url-20261029.py`、`read-compose*.py`、`show-grafana-compose-20261030.py`、`pull-compose-20261030.py`、`push-src-remote-20261030.py` | 探查 Grafana/AM 库、接触点加密、compose 配置 |
| 独立代码库 | `_sql_test/`（Uptime 自研总览/钉钉告警模板/msg-hub 等，372 文件） | 自有项目代码，与监控文档体系并列，**勿并入文档归档** |
| 真资产 | `warehouse-ansible/`（inventory + site + mihomo role） | Ansible 落地配置 |
| 配置快照 | `backup-20260928/`、`backup-20261029/` | 两次变更前的 Grafana 规则/接入点/看板全量备份，**回滚依据** |

---

## 4. 最新全量核验结论（2026-11-03，本轮）

### 4.1 当前健康状态

| 体系 | 结论 |
|---|---|
| 六台机器宝塔面板 | **全绿**：hosts 5 条齐全、node_url 齐全、面板真实代理变量无、bt_hids 6/6 active、curl bt.cn 全 200、今日 NewSsl 报错 0 |
| mihomo（155） | active + 17887 监听 + TUN 网卡名 `Meta`（不是 `Mihomo`，文档自检命令需改）；**但代理出海本身因流量超限被机场拒连**（见 155-mihomo 报告） |
| Grafana 告警 | 规则总数 36（含 prod-mysql-down / prod-postgres-down），4 条离线规则已修 `== bool 0`，无静默回归 |
| Uptime 新站 | `uptime.moyoung.com` 正常，18 任务 / 0 故障；钉钉告警链接已实测为新域名（线上 `dingding.js` mtime 10-19，`grep 10.0.30.155`=0，两链接均 200），旧 `155:3007` 仅存于 9 月 `.bak` |
| Ray 集群 | worker-05 已重装接入，6 节点全 UP，幽灵节点曾清零（44→6）。**GCS 幽灵是否复发需复检** |

### 4.2 仍待处理（按优先级）

> **已实测排除的两项（11-03 大人线上核验）**：
> - ❌ 原「钉钉告警链接写死 `10.0.30.155:3007`」—— 不成立。线上 `dingding.js`（mtime 2026-10-19）已全用 `https://uptime.moyoung.com/...`，`grep 10.0.30.155`=0，两链接均 200；旧 IP 仅存于 9 月 `.bak`。告警确由新站 `uptime-kuma` 容器发出（kuma.db 3 通知器 active，id=3「魔样集群告警」挂 13 监控项）。
> - ❌ 原「新站状态页 description 旧地址」—— 亦非访客可见项（该页 `published:false` 且被自定义路由覆盖），不影响线上。

| # | 事项 | 涉及 | 状态 |
|---|---|---|---|
| 1 | 155 mihomo 流量超限被机场拒连 → 续费或换节点 | 155 | **暂搁置（大人 11-03 定）** |
| 2 | worker-05 硬件根因（Realtek r8169 / IPMI SEL / memtest）未排查；**大人将断电重启 55 做硬件层面验证** | 10.0.30.55 | 待大人断电重启后观察 |
| 3 | GCS 幽灵节点是否复发（新增IP报告 §6 曾 37 个，后重启 ray-head 清到 6） | 155 ray-head | 待复检 |
| 4 | 明文凭据轮换：IPRoyal socks5、HANDOVER 口令、Grafana 接触点 token | 多机 | 建议 |
| 5 | 交接文档 4 处待回写（见核验记录 §二）：bt_hids 覆盖机器数、TUN 网卡名 `Meta`、hosts 需覆盖全六台、补"7897 死代理"坑 | 交接文档 | 待回写 |

---

## 5. 红线（操作前必读）

- **不要动防火墙**；不要动业务容器（55 上 alcor 模拟器、155 上 activity-core/dagster/new-api/martechmng-be/ray-head 等）。
- 改 `prometheus.yml`（单文件 bind mount）用 `install` 原子替换后**必须 `docker restart prometheus`**。
- 改 Grafana 托管对象：PUT 必须带 `provenance:"api"`，**不要**加 `X-Disable-Provenance` 头（新建反之）。
- 改 Uptime `monitor` 表**必须重启容器**（内存实例）；改 `notification.config` 实时生效。
- 跨层同名渠道 ≠ 同群（如 Grafana 与 Uptime 都叫"魔样集群告警"指向不同群）；改通知器名会丢"云监控"关键词导致 310000 拒收（承重墙）。
- 标签铁律：`node`/`instance` 一旦采集永不改名（违反 = 新建时间序列、历史"消失"）。本集群 worker 用主机名，与"用 IP"规范不一致但**现状保留**。
- 本地 Windows 直连 worker SSH 常失败，一律 155 跳板（`hadoop`/`hdfs@100.com`）。

# 监控 / 宝塔运维文档 · Agent 持久记忆

> GitHub：`k2736680-kerr/monitor`（`~/AutoTestTools/Projects/监控`）

## 是什么

魔样基础设施的**本地文档根**：① HyperDX 日志告警 ② Grafana/Prometheus ③ Uptime Kuma ④ warehouse 计算集群；并行一条 **宝塔六机集群**（155 面板 + worker 50/52/53/54/55）。不是可执行单体应用，是指南 + 脚本索引。

## 新对话先读

| 文档 | 何时 |
|------|------|
| **`项目理解.md`** | 四层模型、噪声、钉钉渠道、红线 |
| **`README-监控体系索引.md`** | 导航与核验结论 |
| **`交接文档-宝塔集群运维.md`** | 面板/集群操作 |
| **`交接文档-核验记录.md`** | 文档是否仍准确 |

子目录按 `README-监控体系索引.md` §2–3 跳转，勿在一个文件里堆全部细节。

## 架构要点

- **日志报一次 error ≠ 服务故障** — HyperDX 噪声是优化主战场。
- 生产 Grafana `prod-*` → 魔样生产告警群；非生产 `moyoung-*` → 集群群。
- 155 = `nuc` `10.0.30.155`；worker-01~05 = `.50/.52/.53/.54/.55`。

## 勿动 / 危险

- **不要把交接文档里的历史明文口令抄进 AGENTS 或提交 git**；敏感项应迁到 `~/AutoTestTools/Secrets/` 并轮换（见 `Archives/optimization-reports/14_monitor.md`）。
- 改告警规则、面板、OTel 前确认环境影响；生产拨测在 Uptime Kuma 上。

## Mac 注意

- 纯文档仓；SSH/浏览器登面板与 OS 无关。
- 本机只维护 Markdown；脚本若在 Windows 路径写下，Mac 用 `~/AutoTestTools` 等价目录。

## 先读

- `README-监控体系索引.md` → `项目理解.md`
# R5：真实 Agent 全链路验收归档

R5.6 于 **2026-11-27（UTC+8）** 完成一次固定问题的真实验收：Agent `success`、两个分析区块成功、观察器与实际业务结果核验均为 `PASS`。归档依据代码基线为 `d069317fc5c5e16471172dce9e3a862cc95c1f79`。

本结论仅覆盖该次任务与演示数据。静态语义、真实返回结果、图表配置和浏览器显示分别报告；没有将一次 PASS 推广为全部场景通过或 V1.0 已完成。

## 阅读入口

| 文档 | 内容 |
| --- | --- |
| [完整验收报告](acceptance-report.md) | 范围、真实链路、持久化和恢复结果 |
| [Agent 运行链路](agent-workflow.md) | 实际节点顺序、Mermaid 与调用上限 |
| [SQL 安全与查询验证](sql-validation.md) | 两条实际 SQL、安全门禁和语义边界 |
| [观察器问题与修复](observer-fixes.md) | R5—R5.5 的失败、修复、离线证据 |
| [业务结果对照](business-results.md) | 30 天完整趋势与商品 Top5 |
| [模型用量与费用](model-usage.md) | 供应商 usage、估价与阶段调用范围 |
| [已知问题](known-issues.md) | 排序稳定性、费用、R6 与未覆盖场景 |

## 阶段结论

| 阶段 | 证据性质与结论 |
| --- | --- |
| R5 | Agent failed；观察器解析参数化元数据 SQL 出错，阶段 BLOCKED；模型与业务查询均为 0 |
| R5.1 | 元数据分类修复；33 项离线回归 PASS |
| R5.2 | 模型 HTTP 200、安全校验通过；观察器不支持 CTE 内 WHERE，未发送业务查询；阶段 BLOCKED |
| R5.3 | 作用域、字段来源与异常归因修复；77 项相关离线测试 PASS |
| R5.4 | 原 R3-C 快照的逐订单、逐日期金额等价性核验 PASS；数据库读取 0 |
| R5.5 | 两阶段受控执行策略；47 项新增及受影响离线测试 PASS |
| R5.6 | 一次真实任务 PASS：一次 POST、两次模型请求、两次业务 SELECT、报告持久化及 GET 恢复通过 |
| R6 | 真实浏览器验收 NOT_VERIFIED；已暂停，未启动额外服务 |

33、77、47 是各阶段记录的测试集结果，存在回归覆盖重叠，不相加宣称独立测试总数。本次文档归档不重新执行这些测试。

## 原始证据与公开范围

原始证据保存在本地受保护且被 Git 忽略的 `database/runtime/`。下表路径相对于该目录，仅供本地核验；它们不是公共仓库中的下载链接。本归档提交只包含经过整理的 Markdown，不包含运行脚本、原始日志、备份、截图、凭证或完整运行目录。

| 阶段 | 本地原始报告标识 | SHA-256 |
| --- | --- | --- |
| R5 | `R5-20261125-205654/R5-report.json` | `894beacc8656faaa578299e26a76e26623c7e99c39e4cc155483122a8ed17413` |
| R5.1 | `R5.1-20261125-210815/R5.1-report.json` | `c6d5b810b521f0ce6b107f3e4039427d360d881f101c35d2a46d118e949d4a2e` |
| R5.2 | `R5.2-20261125-212200/R5.2-report.json` | `5e8622206350633d89d94f7634c1bd9259fe020c8e33c9d1f0576d5b515241d5` |
| R5.3 | `R5.3-20261125-213317/R5.3-report.json` | `49edae8e78da401e3b23874df0313cf697d0392ba800f96dbd8a978be995b22f` |
| R5.4 | `R5.4-20261125-221726/R5.4-report.json` | `54fa6a3d7e0818d70ce91ca39fa642fed0fcd183b90f34dd942aa078c26c49ba` |
| R5.5 | `R5.5-20261125-225514/R5.5-report.json` | `89b7fef329ac7c2bedd1f02e3a6bb725831161f9fdbcfdc513e8c8a62cb8672a` |
| R5.6 | `R5.6-20261127-205822/R5.6-report.json` | `f50320a270e55b186aefd0206c4ee86af6eff309ba8698c360860fda0165cb26` |

辅助证据包括 R3-C 的 `sales-trend-30d.csv`、R5.6 的两个 `block-*-query.json`、`analysis-report.json`、`live-audit.json`、`persistence-and-isolation.json`、`chart-validation.json` 和两份 GET 恢复结果。公开表格与统计均从这些证据核对，未追加模型、数据库或浏览器操作。

安全公开不等于原始环境公开：本套文档省略主机用户目录、系统身份、容器唯一 ID、供应商请求 ID 和未脱敏异常。凭证与本地配置继续留在受保护目录。

返回[项目 README](../../../README.md)。

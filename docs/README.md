# AI Data Analyst 交付文档

本文档体系基于源码版本 **0.3.0**、Git 基线 `18bc85a0d4317541cf5c48d5d1fcede6f113718f`，整理于 2026-11-27，交付状态更新至 2026-11-28（UTC+8）。设计说明以当前源码、配置模板和迁移为准；验收结论引用已有归档。本轮仅整理文档，没有执行安装、部署、测试、模型或数据库操作。

## 项目概述

AI Data Analyst 是面向本机演示和开发的自然语言 MySQL 分析助手。Vue 前端提交问题，FastAPI 通过一个有界 LangGraph StateGraph 调用 Qwen 生成候选 SQL，经过 SQLGlot、专用只读账户和执行限制后查询演示库，再以 Pandas、确定性摘要及 ECharts 展示报告，并将结果持久化以供恢复。

核心场景为趋势、Top1—Top5 排名和分类占比，单任务最多两个分析区块。项目不是多 Agent 系统、自动训练平台、任意数据库接入平台或企业级生产服务。功能实现、安全策略、业务语义正确性和验收覆盖是不同事实，不能仅凭 SQL 可执行宣称业务正确。

## 十一类内容

| 类别 | 入口 | 主要读者 |
| --- | --- | --- |
| 1. 项目概述 | 本页；[根 README](../README.md) | 项目访问者、面试官 |
| 2. 功能需求 | [功能与边界](requirements.md) | 使用者、开发人员 |
| 3. 系统架构 | [架构与模块](architecture.md) | 开发人员、维护人员 |
| 4. Agent 工作流 | [StateGraph 设计](agent-workflow.md) | 开发人员、面试官 |
| 5. 数据库设计 | [结构与账户](database-design.md) | 开发人员、维护人员 |
| 6. API | [接口契约与恢复时序](api.md) | 前后端开发人员 |
| 7. SQL 安全 | [门禁与执行限制](sql-safety.md) | 开发人员、维护人员 |
| 8. 安装部署 | [Windows 与 Compose 指南](windows-setup.md)；[迁移说明](stage-2-migration.md) | 部署与维护人员 |
| 9. 用户指南 | [页面与操作](user-guide.md) | 使用者 |
| 10. 测试验收 | [证据分层与结果](testing-acceptance.md) | 所有读者 |
| 11. 已知限制 | [限制与后续优化](limitations.md) | 所有读者 |

架构、工作流、安全流程、ER 和请求恢复时序共五幅 Mermaid 图仅做本轮静态检查；不代表已经在线渲染或完成发布验证。

## 当前状态与可信证据

| 范围 | 状态 | 依据 |
| --- | --- | --- |
| V0.1 | 已完成 | [第一阶段历史记录](stage-1-report.md) |
| V0.2 / V0.3 | CODE_COMPLETE / OFFLINE_PASS | [第二阶段](stage-2-report.md)、[第三阶段](stage-3-report.md) |
| R1—R4 | 既有环境、MySQL、数据与 Text-to-SQL 验收通过 | [R1 记录](environment-isolation-r1.md)、[验收总结](testing-acceptance.md) |
| R5 | 固定任务真实 Agent 全链路 PASS | [R5 归档](acceptance/R5/README.md) |
| R6 | 指定报告与数据源真实浏览器验收 PASS | [R6 归档](acceptance/R6/README.md) |
| R7.1 | 正式交付文档整理完成 | 源码核对及文档静态检查 |
| R7.2 | 六张真实产品截图准备完成 | [截图来源与处理说明](assets/screenshots/README.md)；业务数据为合成演示数据 |
| R7.3 | README 产品展示页完成，PASS_STATIC | [根 README](../README.md)；未验证 GitHub 在线渲染及 README 移动端显示 |
| GitHub 正式发布 | 未执行 | 远程发布和在线验证仍待后续授权 |

R5 的真实调用、SQL、Pandas、持久化与业务结果，以及 R6 的 Canvas、历史恢复、Schema 和响应式证据均保留原归档，不在专题文档中复制完整历史报告。各阶段测试集可能重叠，禁止累加为项目独立测试总数。

## 阅读与维护约定

- 阶段报告中的“本轮”“未验证”“尚未实现”描述当时状态，当前设计以本目录专题文档为准。R5/R6 归档不改写历史。
- 源码是行为依据：API 见路由及 Pydantic 模型，结构见迁移与初始化 DDL，运行参数见 Settings、模板和 Compose。更改实现时应同步相应专题。
- 文档命令是未来人工操作示例，不构成对现有环境安装、迁移、填充、付费或重启的授权。已有数据和服务应先核对，不能盲目重复命令。
- 不将 `.env`、凭证、数据库备份、原始日志或整个运行目录公开。正式产品截图见[来源说明](assets/screenshots/README.md)，均为真实浏览器画面，业务数据为合成演示数据。

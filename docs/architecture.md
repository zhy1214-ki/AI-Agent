# 系统架构

[文档导航](README.md) · [Agent 设计](agent-workflow.md) · [数据库](database-design.md)

## 总体结构

```mermaid
flowchart LR
  UI["Vue 3 页面与路由"] --> Proxy["开发 Vite 或容器 Nginx /api 代理"]
  Proxy --> API["FastAPI 路由与 Pydantic 契约"]
  API --> Service["AnalysisService 幂等与持久化"]
  Service --> APP[("analyst_app")]
  Service --> Graph["单个 LangGraph StateGraph"]
  Graph --> Qwen["Qwen Text-to-SQL"]
  Qwen --> Candidate["结构化候选 SQL"]
  Candidate --> Guard["SQLGlot 与 reader 执行器"]
  Guard --> DEMO[("analyst_demo")]
  DEMO --> Data["受限结果集与 Pandas 分析"]
  Data --> Report["确定性摘要与 ChartSpec"]
  Report --> Service
  API --> Metadata["连接状态与授权 Schema 读取"]
  Metadata --> DEMO
  API --> History["历史和请求状态恢复"]
  History --> APP
  API --> View["报告 JSON 返回前端"]
  View --> Canvas["字段绑定与 ECharts Canvas"]
```

图中 Vite 与 Nginx 是两种部署入口，不是必须串联的两层服务；FastAPI 在开发环境监听 8002，容器内监听 8000。应用记录写入仅发生在服务层，reader 执行器访问演示库；没有跨数据库业务外键。

## 技术栈与代码职责

| 层 | 实现与位置 |
| --- | --- |
| 页面 | Vue 3、TypeScript、Element Plus、Pinia、Vue Router、Axios；[frontend/src](../frontend/src) |
| 图表 | ECharts 6、Canvas；[ChartView](../frontend/src/components/ChartView.vue) 与 [buildChartOption](../frontend/src/utils/chart.ts) |
| HTTP 服务 | FastAPI、Pydantic Settings；[main.py](../backend/app/main.py)、[routes.py](../backend/app/api/routes.py) |
| 业务服务 | [analysis.py](../backend/app/services/analysis.py) 控制请求所有权、结果缓存和历史事务 |
| 工作流 | LangGraph 1.0.10；[workflow.py](../backend/app/agent/workflow.py) 的八个节点 |
| 模型 | HTTPX 兼容接口调用 Qwen；[qwen.py](../backend/app/services/qwen.py) 校验 SQLProposal |
| SQL | SQLGlot 28.10.1、SQLAlchemy 2、PyMySQL；[sql_safety.py](../backend/app/services/sql_safety.py)、[query.py](../backend/app/services/query.py) |
| 分析与图表契约 | Pandas 2.3.3、Decimal、ChartSpec；[data_analysis.py](../backend/app/services/data_analysis.py)、[charts.py](../backend/app/services/charts.py) |
| 存储与演进 | MySQL 8.0、Alembic 0001/0002；[模型](../backend/app/models/records.py)、[迁移](../backend/alembic/versions) |

前端版本范围见 [package.json](../frontend/package.json)，实际依赖由 package-lock.json 固定；Python 的运行范围、开发入口与精确验证快照分别由 requirements.txt、requirements-dev.txt、requirements-dev.lock.txt 表达。已验证独立环境为 CPython 3.13.13；精确锁文件需要 Python 3.12+，不把源码可用语法版本等同于依赖可安装版本。

## 状态与信任边界

前端 pending Map 仅复用一次已发 POST 的 Promise；刷新后通过 GET 恢复。真正的唯一执行权和结果缓存位于 analyst_app。应用重启不会自动重放已失败或过期任务；这不是持久化 LangGraph checkpoint。

模型只拿授权 Schema 与问题生成候选 SQL，不生成统计值、摘要代码或可执行图表脚本。SQL 安全检查不能证明全部业务语义；R5 的参考结果比较属于独立验收观察器，没有作为生产节点写入工作流。

数据库连接按 app/demo/seed/admin 分离。HTTP API 不调用初始化、填充或迁移脚本；FastAPI 创建应用时加载配置和路由，不自动连接数据库或迁移。生产业务路由并非统一只读：分析会写应用库，状态 GET 可能归并过期记录，见 [API 语义](api.md)。

默认面向本机开发，未实现认证和公网服务治理。Compose 的 MySQL 独立资源已有验收，但完整前后端镜像联调仍是未验证部署范围，见[部署指南](windows-setup.md)与[限制](limitations.md)。

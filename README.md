# AI Data Analyst

**基于 LangGraph 与 Text-to-SQL 的智能数据库分析助手。**

用自然语言查询业务数据，查看可核查的 SQL、统计指标与图表，并随时恢复历史报告。项目覆盖从 Vue 界面、AI 分析工作流到 MySQL 安全执行和报告持久化的完整实现，面向本地演示与开发，当前版本 **0.3.0**。

`Vue 3 · TypeScript · Element Plus · ECharts`<br>
`Python · FastAPI · LangGraph · Qwen`<br>
`MySQL · SQLAlchemy · PyMySQL · SQLGlot · Pandas`

[快速开始](#快速开始) · [开发历程](#开发历程) · [项目文档](#项目文档) · [测试与真实验收](#测试与真实验收)

![真实多区块分析报告：30天销售趋势与商品Top5](docs/assets/screenshots/analysis.png)

*真实浏览器中的已保存报告：30 天销售趋势、商品 Top5 与统计指标。业务数据均为合成演示数据，不是真实客户数据。*

## 核心功能

| 功能 | 可以做什么 |
| --- | --- |
| 自然语言查询 | 描述分析对象、日期和条件，由 Qwen 结合授权 Schema 生成结构化候选 SQL |
| SQL 安全执行 | 校验表、字段和只读语法，在专用账户及资源限制下执行查询 |
| 智能数据分析 | 用 Pandas 与 Decimal 计算合计、均值、趋势和排名，生成有数据依据的摘要 |
| 多区块可视化报告 | 一个问题最多生成两个分析区块，分别展示 SQL、指标、图表及数据表格 |
| 数据源与 Schema | 查看预配置 MySQL 的连接状态、五张授权业务表及字段结构 |
| 历史报告恢复 | 从历史记录或原 request_id 恢复已保存结果，不重新发起分析 |

## 产品界面

六张图片均来自真实浏览器，使用统一的 AI Data Studio 主题；业务数据为合成演示数据。点击图片可查看原图，拍摄来源与裁剪说明见[截图说明](docs/assets/screenshots/README.md)。

### AI 探索入口

自然语言输入、快捷问题、最近报告和数据源状态，集中在一个首页。

![AI探索首页，读取既有合成演示报告](docs/assets/screenshots/overview.png)

### SQL 详情

打开报告中的 SQL 抽屉，核对查询语句、执行状态和返回行数，不触发重新执行。

![真实报告的SQL详情抽屉](docs/assets/screenshots/sql-details.png)

### 数据源与 Schema

查看预配置只读数据源及五张授权表，再展开字段名、类型、可空属性和业务说明。

![真实MySQL数据源及五张授权表](docs/assets/screenshots/datasource.png)

![真实orders表的Schema抽屉](docs/assets/screenshots/schema.png)

### 历史报告

浏览已保存的分析结果，重新打开完整报告，刷新后继续查看。

![真实历史报告画廊，业务数据为合成演示数据](docs/assets/screenshots/history.png)

## 系统架构

```mermaid
flowchart TB
  subgraph Front["前端展示层"]
    UI["Vue 3 / ECharts"]
  end
  subgraph Service["FastAPI 服务层"]
    API["API / Pydantic"]
    App["请求幂等 / 历史持久化"]
  end
  subgraph Agent["LangGraph Agent 编排层"]
    Graph["单 Agent / 有界 StateGraph"]
  end
  subgraph Tools["Qwen 模型与 SQL 安全执行层"]
    Qwen["Qwen / SQLProposal"]
    Guard["SQLGlot 白名单"]
    Reader["只读 SQL 执行器"]
  end
  subgraph Data["MySQL 及数据分析层"]
    APP[("analyst_app")]
    DEMO[("analyst_demo")]
    Stats["Pandas / Decimal / ChartSpec"]
  end
  UI --> API
  API --> App
  App --> Graph
  App -->|请求与报告| APP
  Graph -->|SQL 生成| Qwen
  Graph -->|安全校验| Guard
  Graph -->|查询执行| Reader
  Reader -->|reader 账户| DEMO
  Graph -->|结果分析| Stats
```

图示表达分层与模块关系，不是逐次调用时序。LangGraph 协调 SQL 生成、安全校验、只读执行和确定性分析；查询结果用于生成报告，FastAPI 返回报告数据，由浏览器 ECharts 渲染。应用库保存请求与历史，演示库供 reader 查询。

[详细架构](docs/architecture.md) · [数据库 ER 图](docs/database-design.md) · [API 与历史恢复时序](docs/api.md)

## Agent 工作流

```mermaid
flowchart TB
  Question["自然语言提问"] --> Plan["任务规划"]
  Plan --> Schema["Schema 读取"]
  Schema --> Generate["SQL 生成"]
  Generate --> Validate["安全校验"]
  Validate --> Execute["只读执行"]
  Execute --> Analyze["数据分析"]
  Analyze --> Report["可视化报告"]
```

这是便于理解的**概念主链**，不替代实际工作流定义。项目使用单个 StateGraph，按规则规划最多两个区块；每区块最多一次模型请求与一次业务 SELECT，规划和摘要不额外调用模型，失败不自动重试。

完整八节点流程、失败分支、区块循环及图外持久化机制见 [Agent 设计](docs/agent-workflow.md)；请求幂等与恢复契约见 [API 文档](docs/api.md)。

## 技术与工程亮点

- **权限与数据隔离**：reader 仅获五张业务表的逐表 SELECT 权限；应用账户保存请求与报告，初始化及填充使用独立脚本账户。
- **多层 SQL 防护**：SQLGlot AST 与字段来源白名单、运行时权限复核、同连接只读事务；默认超时 3000ms、最多 200 行、结果字符数阈值 200000。
- **持久化幂等**：数据库唯一执行权和终态缓存防止同一请求重复分析，报告与必要会话事务保存；响应丢失优先恢复原 request_id。
- **可核查的分析结果**：Pandas/Decimal 统计、确定性摘要和图表字段绑定均基于实际返回数据，不执行模型生成的 Python 或 JavaScript。

查询限制是资源边界，不是性能承诺。实现细节见 [SQL 安全机制](docs/sql-safety.md)与 [Agent 设计](docs/agent-workflow.md)。

## 开发历程

从基础界面到真实数据链路，再到响应式修复与交付展示。以下导航按现有 Git 提交内容归类。

| 阶段 | 开发内容 | 提交 |
| --- | --- | --- |
| Stage 01 | 基础架构与 UI | [2e4faa23](https://github.com/zhy1214-ki/AI-Agent/commit/2e4faa23ddb1cd0226d9952468f29873f0ab228c) |
| Stage 02 | Text-to-SQL 与安全查询 | [a0433995](https://github.com/zhy1214-ki/AI-Agent/commit/a043399577e221ba420c7b454739b43c23391f5d) |
| Stage 03 | LangGraph 与数据分析 | [3c7cff99](https://github.com/zhy1214-ki/AI-Agent/commit/3c7cff99c3188d9a96b1213bea24bdd94b9e7669) |
| Stage 04 | 环境隔离、MySQL 初始化修复与 TopN 规则增强 | [23bd1c81](https://github.com/zhy1214-ki/AI-Agent/commit/23bd1c8162f1629387173bd58345b57bbbebf9cd) · [44590be5](https://github.com/zhy1214-ki/AI-Agent/commit/44590be5450d18bd2e5261cdb491ee1ce04999a2) · [d069317f](https://github.com/zhy1214-ki/AI-Agent/commit/d069317fc5c5e16471172dce9e3a862cc95c1f79) |
| Stage 05 | 真实 Agent 全链路验收归档 | [e04e6408](https://github.com/zhy1214-ki/AI-Agent/commit/e04e64087a0d6af85a78321ac45a9439ad2b485c) |
| Stage 06 | 前端修复与真实浏览器验收归档 | [352ec548](https://github.com/zhy1214-ki/AI-Agent/commit/352ec54811634f94bc7489091a12b9e185389fc0) · [18bc85a0](https://github.com/zhy1214-ki/AI-Agent/commit/18bc85a0d4317541cf5c48d5d1fcede6f113718f) |
| Stage 07 | 项目文档与产品展示 | [c56ccb99](https://github.com/zhy1214-ki/AI-Agent/commit/c56ccb9939d314a7f89a39f91e558f39e36b2561) |

[查看完整提交历史](https://github.com/zhy1214-ki/AI-Agent/commits/main/)

## 测试与真实验收

| 范围 | 已验证的关键结果 | 记录 |
| --- | --- | --- |
| 真实 Agent 链路 | 2 次 Qwen 请求、2 次 MySQL 业务查询，完成趋势与 Top5 两个区块，Pandas、报告持久化及历史恢复通过 | [R5 完整报告](docs/acceptance/R5/README.md) |
| 真实浏览器 | ECharts Canvas、SQL 抽屉、历史恢复、五表 Schema，以及 390/768/1440px 的指定真实报告展示通过 | [R6 完整报告](docs/acceptance/R6/README.md) |
| 离线与 Mock | 定向测试、前端构建及 Mock 浏览器回归分别留有记录，不替代真实数据库或模型验收 | [测试与验收总结](docs/testing-acceptance.md) |

固定演示场景为 **2026-10-24 至 2026-11-22**，仅统计 paid/completed 订单：30 天销售额合计 **295604.00 元**，商品 Top5 ID 为 **2、1、6、3、4**。[业务参考对照](docs/acceptance/R5/business-results.md)保留逐日与商品金额，[模型用量](docs/acceptance/R5/model-usage.md)记录供应商 Token 与费用估算。

上述结论限定于指定任务、演示数据和已测视口；不同阶段测试可能重叠，不累计为独立测试总数。

## 快速开始

环境要求：**Python 3.12+、Node.js 22.12+**；真实分析另需 **MySQL 8.0 与 Qwen Key**。已验证的独立 Python 环境为 3.13.13。完整步骤见[安装与部署指南](docs/windows-setup.md)，以下为未来人工操作示例。

仅首次安装，在项目根目录选择独立解释器；已有环境直接复用：

```powershell
if (Test-Path -LiteralPath '.venv-r1') { throw '已有环境请先核对并复用' }
& '<独立Python可执行文件路径>' -m venv .venv-r1
.\.venv-r1\Scripts\python.exe -m pip install -r backend\requirements-dev.lock.txt
if (-not (Test-Path -LiteralPath 'backend\.env')) { Copy-Item backend\.env.example backend\.env }
Push-Location frontend
npm ci
Pop-Location
```

依据模板补齐 `backend/.env`。下面仅为配置摘要，凭证均为占位符；初始化另需管理员和 seed 密码，四个账户密码必须不同。

```dotenv
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3307
APP_DB_PASSWORD="<APP_PASSWORD>"
DEMO_DB_PASSWORD="<READER_PASSWORD>"
QWEN_MODEL=qwen-plus
QWEN_API_KEY="<QWEN_API_KEY>"
```

模板使用 analyst_app、analyst_demo 两库及专用账户。真实分析前按指南完成[数据库准备](docs/windows-setup.md)和[应用迁移](docs/stage-2-migration.md)；已有库不要重复初始化或填充。只看界面示例可保留空凭证。

依赖、配置和数据库就绪，且端口空闲时，从项目根目录启动后端：

```powershell
.\.venv-r1\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8002
```

另一个终端从项目根目录启动前端：

```powershell
cd frontend
npm run dev
```

| 服务 | 开发 / 宿主机入口 | Compose 内部 |
| --- | --- | --- |
| 网页 | 开发 [127.0.0.1:5174](http://127.0.0.1:5174)；容器网页 [127.0.0.1:8082](http://127.0.0.1:8082) | frontend:80 |
| FastAPI | 开发 [127.0.0.1:8002](http://127.0.0.1:8002)，[API 文档](http://127.0.0.1:8002/docs) | backend:8000，不发布宿主机端口 |
| MySQL | `127.0.0.1:3307` | mysql:3306 |

Vite 使用 strictPort，`/api` 代理到 8002。CORS 与容器配置见[环境模板](backend/.env.example)及[部署指南](docs/windows-setup.md)；完整 Compose 应用镜像联调仍未验证。

## 项目文档

[完整交付文档导航](docs/README.md)

| 内容 | 入口 |
| --- | --- |
| 功能与使用 | [功能范围](docs/requirements.md) · [用户指南](docs/user-guide.md) |
| 架构与 Agent | [系统架构](docs/architecture.md) · [工作流设计](docs/agent-workflow.md) |
| 数据与接口 | [数据库 / ER](docs/database-design.md) · [API / 恢复时序](docs/api.md) |
| 安全与部署 | [SQL 安全](docs/sql-safety.md) · [安装部署](docs/windows-setup.md) · [迁移](docs/stage-2-migration.md) |
| 测试与证据 | [验收总结](docs/testing-acceptance.md) · [R5 真实 Agent](docs/acceptance/R5/README.md) · [R6 真实前端](docs/acceptance/R6/README.md) |
| 展示与边界 | [截图来源](docs/assets/screenshots/README.md) · [已知限制](docs/limitations.md) |

代码入口：[后端与 Agent](backend/app) · [Vue 前端](frontend/src) · [数据库脚本](database)

## 已知限制

- **排序稳定性**：已保存 Top5 SQL 的最外层缺少 ORDER BY，单次结果正确不保证跨次最终顺序稳定。
- **资源与部署**：ECharts 分包约 556 kB，保留构建警告；全新环境部署和完整 Compose 应用联调尚未实际复验。
- **业务语义**：复杂 SQL 的静态业务语义无法全部证明；安全校验通过与参考结果核验是不同结论。
- **适用范围**：规划器按规则识别意图，固定数据源、最多两个区块；单次真实验收不覆盖全部场景，项目未实现用户认证或企业级生产治理。
- **模型费用**：现有记录为供应商用量对应的费用估算，未核销实际账单。

完整边界见[限制与后续优化](docs/limitations.md)。本版 README 的分层图和新排版仅完成静态检查，需另行在线复验。

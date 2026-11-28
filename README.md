# AI Data Analyst

**基于 LangGraph 与 Text-to-SQL 的智能数据库分析助手。**

用自然语言提出业务问题，让 Qwen 生成结构化 SQL，经安全校验与专用只读账户执行，再用 Pandas、图表和可恢复的历史报告呈现结果。面向本地演示与开发，当前版本 **0.3.0**。

`Vue 3 · TypeScript`　`Python · FastAPI · LangGraph`　`Qwen · MySQL 8.0`

[快速开始](#快速开始) · [完整文档](docs/README.md) · [真实验收](#真实验收) · [已知限制](#已知限制)

![AI Data Analyst真实多区块分析报告，业务数据为合成演示数据](docs/assets/screenshots/analysis.png)

*真实浏览器中的已保存报告：30 天销售趋势、商品 Top5 与统计指标。所有业务数据均为合成演示数据，不是真实客户数据；不是 Mock API 或本轮重新生成的结果。*

## 核心功能

| 能力 | 已实现的行为 |
| --- | --- |
| 自然语言查询 | Qwen 结合授权 Schema 与问题生成候选 SQL，后端严格校验 SQLProposal 结构，提示词明确对象、日期与过滤要求 |
| SQL 安全执行 | SQLGlot MySQL AST、表/字段白名单及运行时权限核验，通过后执行重新生成的只读 SQL |
| LangGraph 分析 | 单 Agent、单 StateGraph，规则规划最多两个区块，每区块最多一次模型请求与一次业务查询 |
| 确定性统计 | Pandas 与 Decimal 处理受限结果集，计算合计、均值、趋势与排名摘要 |
| 图表与多区块报告 | 成功区块包含 SQL、统计指标与数据表；按结果生成 ECharts line/bar/pie/donut，无法成图时回退表格 |
| 数据源与 Schema | 检测预配置 MySQL，展示五张授权业务表及字段结构，不提供任意连接编辑保存 |
| 历史与请求恢复 | request_id 持久化幂等、完整报告快照、刷新与原请求 GET 恢复，不自动重新分析 |

## 产品界面

本页六张图均来自真实浏览器，沿用同一 AI Data Studio 主题；业务结果是合成演示数据。点击配图可查看原图，来源、尺寸与裁剪记录见[截图说明](docs/assets/screenshots/README.md)。

### AI 探索入口

![当前AI探索首页，卡片读取既有合成演示报告](docs/assets/screenshots/overview.png)

自然语言输入、快捷问题、最近报告与只读数据源状态，集中在一个入口。

### SQL 可核查，报告可回看

<table width="100%">
  <tr>
    <td width="50%" valign="top">
      <strong>SQL 详情</strong>
      <p>查看既有 SQL、执行状态与返回行数，不触发重新执行。</p>
      <a href="docs/assets/screenshots/sql-details.png"><img src="docs/assets/screenshots/sql-details.png" width="100%" alt="合成演示报告的只读SQL详情"></a>
    </td>
    <td width="50%" valign="top">
      <strong>历史报告</strong>
      <p>从已保存的分析快照继续探索，刷新不重发分析任务。</p>
      <a href="docs/assets/screenshots/history.png"><img src="docs/assets/screenshots/history.png" width="100%" alt="真实历史报告画廊，业务数据为合成演示数据"></a>
    </td>
  </tr>
</table>

### 数据源与结构一目了然

<table width="100%">
  <tr>
    <td width="50%" valign="top">
      <strong>数据源</strong>
      <p>真实连接状态、授权表清单与预配置只读访问模式。</p>
      <a href="docs/assets/screenshots/datasource.png"><img src="docs/assets/screenshots/datasource.png" width="100%" alt="真实MySQL演示数据源及五张授权表"></a>
    </td>
    <td width="50%" valign="top">
      <strong>Schema</strong>
      <p>查看字段名、类型、可空属性及业务说明。</p>
      <a href="docs/assets/screenshots/schema.png"><img src="docs/assets/screenshots/schema.png" width="100%" alt="真实orders表结构抽屉"></a>
    </td>
  </tr>
</table>

## 系统架构

```mermaid
flowchart LR
  UI["Vue 3 / TypeScript"] --> API["FastAPI"]
  API --> Service["AnalysisService"]
  Service -->|幂等与历史| APP[("analyst_app")]
  Service -->|运行工作流| Graph["LangGraph"]
  Graph -->|生成候选 SQL| Qwen["Qwen Text-to-SQL"]
  Graph -->|安全校验与查询| Guard["SQLGlot / reader 执行器"]
  Guard -->|只读访问| DEMO[("analyst_demo")]
  Graph -->|分析查询结果| Data["Pandas / Decimal"]
  Graph -->|构建报告| Report["确定性摘要 / ChartSpec"]
  Data -->|统计结果| Report
  Graph -->|报告返回| Service
  Service -->|响应| API
  API -->|报告 JSON| UI
  UI --> Charts["ECharts Canvas"]
```

这是模块关系示意，不是严格的运行时调用时序。Graph 协调各工具；权限预检先于模型请求，执行连接还会复核权限、结构和 AST。应用库负责幂等及历史，演示库供 reader 查询，图表在浏览器渲染。详见[系统架构](docs/architecture.md)、[数据库 ER](docs/database-design.md)及[请求恢复时序](docs/api.md)。

## Agent 工作流

```mermaid
flowchart TD
  Start["START"] --> Plan["plan：规则规划"]
  Plan -->|成功| Schema["schema：授权结构"]
  Schema -->|成功| Generate["generate_sql：Qwen"]
  Generate -->|成功| Validate["validate_sql：SQLGlot"]
  Validate -->|成功| Execute["execute_query：只读查询"]
  Execute -->|成功| Analyze["analyze_data：Pandas"]
  Analyze -->|成功| Chart["build_chart：可信图表"]
  Chart -->|成功| More{"还有计划区块且无错误？"}
  More -->|是| Generate
  More -->|否| Summarize["summarize：确定性汇总"]
  Plan -->|失败| Summarize
  Schema -->|失败| Summarize
  Generate -->|失败| Summarize
  Validate -->|失败| Summarize
  Execute -->|失败| Summarize
  Analyze -->|失败| Summarize
  Chart -->|失败| Summarize
  Summarize --> End["END"]
```

最多两个计划区块、两次模型请求和两次业务 SELECT，最多 16 条节点记录；权限及 Schema 元数据读取另计。回边处理下一计划区块，不是失败重试。规划与汇总不额外调用模型，错误后保留成功区块并明确 partial/failed。持久化由图外的 AnalysisService 完成，不使用外部 checkpoint 或后台自动重放。详见[工作流设计](docs/agent-workflow.md)。

## 工程亮点

- **账户与数据隔离**：reader 仅获五张业务表的逐表 SELECT 权限，app 在应用库保存请求与报告；seed、admin 仅用于显式运行的独立数据库脚本。
- **多层 SQL 门禁**：AST 与字段来源校验、严格 SHOW GRANTS/角色核验、同连接只读事务；失败不回退管理员，不自动修改权限或修复 SQL。
- **有界资源**：默认查询超时 3000ms、最多 200 行、结果字符数阈值 200000；这是执行限制，不是性能承诺。
- **可恢复的持久化幂等**：数据库主键预留唯一执行权并缓存终态，success/partial 的报告与必要会话在同一事务保存；failed/interrupted 不新增历史报告。响应丢失先 GET 原 ID，不自动重复付费。过期状态 GET 可能将 processing 更新为 interrupted，并不继续执行。
- **可信展示契约**：Pandas/Decimal 统计与确定性摘要；ChartSpec 绑定真实结果字段，不执行模型生成的 Python、JavaScript 或任意 ECharts 代码。

详细实现见 [SQL 安全机制](docs/sql-safety.md)与 [API 契约](docs/api.md)。

## 真实验收

| 证据类型 | 已有结果 | 归档 |
| --- | --- | --- |
| R5.6 真实 Agent | 固定任务 success，两个区块；2 次真实 Qwen、2 次 MySQL 业务 SELECT，Pandas、报告持久化及 GET 恢复通过 | [R5](docs/acceptance/R5/README.md) |
| R6-G 真实浏览器 | 11 项验收条件通过；390/768/1440px 真实报告、ECharts Canvas、五表20字段、SQL抽屉与历史恢复 | [R6](docs/acceptance/R6/README.md) |
| R6-F 离线 | 22 项相关前端测试及构建通过 | [修复与回归](docs/acceptance/R6/ui-fixes.md) |
| R6-F Mock 浏览器 | 8 项通过；合成 API 的六种视口及两项加载文案，不等于真实数据库联调 | [响应式矩阵](docs/acceptance/R6/responsive-validation.md) |

真实参考区间为 **2026-10-24 至 2026-11-22**，仅统计 paid/completed：30 天销售额合计 **295604.00 元**，商品 Top5 ID 为 **2、1、6、3、4**。[完整业务对照](docs/acceptance/R5/business-results.md)保留逐日及商品金额；[模型用量](docs/acceptance/R5/model-usage.md)记录供应商 usage 与当时估算。

不同阶段测试集可能重叠，不累加为独立测试总数。以上是指定任务及演示数据的证据，不代表所有业务场景、新环境部署或正式发布已完成。本次 README 整理没有新增模型、数据库或浏览器操作。

## 快速开始

需要兼容的 **Python 3.12+、Node.js 22.12+**；真实分析另需 **MySQL 8.0 与 Qwen Key**。已有独立 Python 3.13.13 环境通过验收。先阅读[安装与部署指南](docs/windows-setup.md)，已有环境应复用，不覆盖或重复初始化。以下仅为人工操作示例，本轮未执行。

仅首次安装，在项目根目录选择独立解释器：

```powershell
if (Test-Path -LiteralPath '.venv-r1') { throw '已有环境请先核对并复用' }
& '<独立Python可执行文件路径>' -m venv .venv-r1
.\.venv-r1\Scripts\python.exe -m pip install -r backend\requirements-dev.lock.txt
if (-not (Test-Path -LiteralPath 'backend\.env')) { Copy-Item backend\.env.example backend\.env }
Push-Location frontend
npm ci
Pop-Location
```

`backend/.env` 配置摘要如下，其余保持模板并按指南核对。所有凭证值均为占位符，不可直接使用；真实初始化还需 MYSQL_ADMIN_PASSWORD、DEMO_SEED_PASSWORD，管理员、app、reader、seed 四个密码必须互不相同。建库、迁移及填充分别确认，不对已有实例盲目重跑。

```dotenv
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3307
APP_DB_PASSWORD="<APP_PASSWORD>"
DEMO_DB_PASSWORD="<READER_PASSWORD>"
QWEN_MODEL=qwen-plus
QWEN_API_KEY="<QWEN_API_KEY>"
```

模板固定应用库 analyst_app、演示库 analyst_demo，使用 analyst_app_user 和 analyst_reader。只看界面示例可不配置数据库和 Key；真实分析需先完成[数据库准备](docs/windows-setup.md)与[应用迁移](docs/stage-2-migration.md)。

依赖和配置就绪、端口空闲时，在根目录启动后端：

```powershell
.\.venv-r1\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8002
```

另一个终端从项目根目录进入前端：

```powershell
cd frontend
npm run dev
```

| 服务 | 开发 / 宿主机入口 | Compose 内部 |
| --- | --- | --- |
| 网页 | 开发 http://127.0.0.1:5174；容器网页 http://127.0.0.1:8082 | frontend:80 |
| FastAPI | 开发 http://127.0.0.1:8002，接口文档为 /docs | backend:8000，不发布宿主机端口 |
| MySQL | 127.0.0.1:3307 | mysql:3306 |

Vite 使用 strictPort，/api 代理到 8002；CORS 名称及容器配置见[环境模板](backend/.env.example)和[部署指南](docs/windows-setup.md)。完整 Compose 应用镜像联调仍未验证，不把本机启动结果当作容器部署通过。

## 技术栈与目录

| 层 | 技术 |
| --- | --- |
| 前端 | Vue 3、TypeScript、Vite、Element Plus、Pinia、Vue Router、Axios、ECharts |
| 服务与 Agent | Python、FastAPI、Pydantic Settings、HTTPX、LangGraph 1.0.10、Qwen |
| 查询与存储 | SQLGlot 28.10.1、SQLAlchemy 2、PyMySQL、MySQL 8.0、Alembic |
| 统计 | Pandas 2.3.3、Decimal |

```text
backend/      # FastAPI、StateGraph、SQL安全、统计、持久化及迁移
frontend/     # Vue页面、图表、数据表与SQL抽屉
database/     # 初始化与模拟数据脚本
docs/         # 正式设计、部署、用户指南及R5/R6验收归档
```

依赖以 Python 锁文件及前端 package-lock.json 为依据；Docker 后端当前安装范围依赖，不宣称所有部署完全可重复。

## 项目文档

[完整文档导航](docs/README.md)涵盖十一类交付内容，README 只保留产品入口与核心说明。

| 内容 | 文档 |
| --- | --- |
| 功能与使用 | [功能范围](docs/requirements.md) · [用户指南](docs/user-guide.md) |
| 架构与 Agent | [系统架构](docs/architecture.md) · [工作流设计](docs/agent-workflow.md) |
| 数据与接口 | [数据库/ER](docs/database-design.md) · [API/恢复时序](docs/api.md) |
| 安全与部署 | [SQL安全](docs/sql-safety.md) · [安装部署](docs/windows-setup.md) · [迁移](docs/stage-2-migration.md) |
| 测试与证据 | [验收总结](docs/testing-acceptance.md) · [R5真实Agent](docs/acceptance/R5/README.md) · [R6真实前端](docs/acceptance/R6/README.md) |
| 展示与边界 | [截图来源](docs/assets/screenshots/README.md) · [已知限制](docs/limitations.md) |

## 已知限制

- **Top5 跨次排序**：已保存 SQL 最外层缺少显式 ORDER BY，本次结果正确，不保证未来执行的最终顺序稳定。
- **构建分包**：ECharts 分包约556 kB，保留默认体积警告，尚未在本阶段优化。
- **静态语义**：复杂 SQL 的业务语义并非全部可证明；R5 两个区块的 SEMANTIC_NOT_VERIFIED 与真实结果核验 PASS 分别记录。
- **覆盖范围**：单次真实任务不代表全部问题、数据、浏览器或生产场景通过；本项目没有用户认证或企业级生产服务治理。
- **费用与发布**：模型费用为估算，未核销实际账单；新环境部署、完整 Compose 联调及 GitHub 正式发布没有由本次文档整理补验。
- **展示验证**：GitHub README、Mermaid 在线渲染及 README 移动端显示尚未验证；现有真实浏览器证据针对产品页面。

更完整的边界与后续方向见[限制与优化](docs/limitations.md)。

# AI Data Analyst

一个以分析报告为中心的轻量级 AI 数据分析助手。目标是通过自然语言查询 MySQL，以图表、指标与文字报告呈现有依据的业务洞察。

**当前源码版本：0.3.0。R5.6 固定日期、两个区块的真实 Agent 全链路验收通过；R6-G 已完成同一持久化报告的真实浏览器、响应式、历史恢复及数据源 Schema 验收。结论限于已验收范围，不能标记为 V1.0、所有业务场景或 GitHub 正式发布完成。**

| 阶段 | 当前状态 |
| --- | --- |
| V0.1 | 已完成 |
| V0.2 | CODE_COMPLETE / OFFLINE_PASS |
| V0.3 | CODE_COMPLETE / OFFLINE_PASS |
| R1 | 环境隔离与健康联调 PASS |
| R2 | 独立 MySQL、初始化及真实只读查询验收 PASS |
| R3 | 迁移至 0002、2610 条模拟数据及统计验收 PASS |
| R4 | 真实 Qwen Text-to-SQL 与业务语义验收 PASS |
| R5 | R5.6 单次真实 Agent 全链路验收 PASS |
| R6 | R6-G 真实浏览器与数据源验收 PASS；三项 UI 问题已修复 |
| R7 | 未开始；产品展示截图筛选及发布准备待单独授权 |

## R5 真实 Agent 验收

[R5 验收文档入口](docs/acceptance/R5/README.md)整理首次失败、观察器修复、金额等价性、两阶段验收策略及最终真实结果，原始运行文件继续留在受保护的 Git 忽略目录。

2026-11-27 的成功任务仅执行一次分析 POST：两次真实 qwen-plus 请求、两次 analyst_reader 业务 SELECT，零自动重试。两个区块均 success，30 天趋势逐日匹配，合计 **295604.00 元**；商品 Top5 ID 为 **2、1、6、3、4**。Pandas、图表配置、报告持久化和请求/历史 GET 恢复均 PASS，详见[完整报告](docs/acceptance/R5/acceptance-report.md)与[完整业务结果](docs/acceptance/R5/business-results.md)。

供应商 usage 为输入 2169、输出 661、合计 2830 Token；标准费用估算 **¥0.0030572**，未核对实际账单。两个区块静态业务语义仍为 `SEMANTIC_NOT_VERIFIED`，经明确授权受控执行后通过实际结果核验，未将静态状态改写为 PASS。Top5 最外层 SQL 缺少 ORDER BY，跨次排序稳定性尚未保证，见[已知问题](docs/acceptance/R5/known-issues.md)。R5 当时只验证图表配置，后续 R6-G 已补齐指定报告的真实浏览器渲染。本次归档没有新增模型或数据库调用。

## R6 真实前端验收

[R6 验收文档入口](docs/acceptance/R6/README.md)记录首次 PARTIAL、三项 UI 最小修复、离线与 Mock 证据及最终 R6-G PASS。22 项相关前端离线测试、前端构建、8 项 Mock 浏览器回归和 11 项真实验收条件均通过；这些属于不同验证集合，本次归档复用结果，不重复执行。

真实 Edge 在 **390、768、1440px** 读取同一 R5.6 报告，确认金额格式、原始精度提示、卡片无溢出、手机 SQL 按钮/抽屉及历史加载/恢复文案；**320、375、1024px** 复用 Mock 证据。实际 ECharts Canvas 展示 30 点趋势与 5 项商品排名，总额 **295604.00 元**，名称、金额及本次顺序匹配，见[响应式矩阵](docs/acceptance/R6/responsive-validation.md)及[完整报告](docs/acceptance/R6/acceptance-report.md)。

数据源页面通过真实 `analyst_reader` 只读连接，五张业务表、20 个字段及类型展示通过；非预期浏览器错误为 0。R6-G 的模型调用、业务统计 SELECT、分析 POST 和数据库写入均为 0，仅读取既有应用报告和必要元数据；临时服务及浏览器已关闭。32 张最终截图及审计原件留在受保护、Git 忽略目录，本轮只归档脱敏文档，产品展示截图留待 R7 筛选。已知分包警告、跨次排序和静态语义边界见 [R6 已知问题](docs/acceptance/R6/known-issues.md)。

首页、工作台与报告画廊中的预览明确标为「界面示例」，只用于展示布局，不是模型输出或数据库查询结果。关闭「显示界面示例」后读取历史 API；仅用户主动提交才会生成 request_id 并 POST。刷新页面只查询原请求，不自动重发模型请求，不用固定示例冒充查询结果。

## 页面预览

![探索首页，报告卡片均为界面示例](docs/screenshots/home.png)

| 分析工作台（示例） | 数据源中心（示例结构） |
| --- | --- |
| ![工作台](docs/screenshots/analysis.png) | ![数据源](docs/screenshots/datasource.png) |

其他截图：[历史报告](docs/screenshots/history.png)、[手机首页](docs/screenshots/home-mobile.png)。截图由本地 Edge / Playwright 生成，展示数据全部有示例标识。

## 技术栈与当前功能

- 后端：Python 3.11+、FastAPI、Pydantic Settings、SQLAlchemy 2、PyMySQL、Alembic、HTTPX、SQLGlot 28.10.1、LangGraph 1.0.10、Pandas 2.3.3。
- 前端：Vue 3、TypeScript、Vite、Element Plus、Pinia、Vue Router、Axios、Apache ECharts。
- 数据库：MySQL 8.0；`analyst_app` 保存应用记录，`analyst_demo` 承载演示业务数据。
- UI：顶部导航、开放画布、浅色蓝紫主题、卡片报告；六种宽度有 Mock 响应式证据，390/768/1440px 已通过指定真实报告验收。
- 已实现：四个页面、问题输入与快捷填充、示例图表与动态数量指标、数据表格、SQL 只读抽屉与复制、报告标题搜索、数据库状态检测、授权表结构读取、历史快照读取。
- 工程基础：统一 API 错误、参数验证、OpenAPI、独立数据库账户初始化、Alembic 初始迁移、90 天相对日期演示数据、自动化测试、可选 Compose 配置。
- 第二阶段：结构化 Text-to-SQL、AST 表/字段白名单、实际权限核验、只读事务/超时/行数限制、请求幂等及历史快照保存。见 [阶段报告](docs/stage-2-report.md)。
- 第三阶段：单 StateGraph、最多两条计划查询、Pandas 统计/趋势/TopN、四类可信图表、多区块报告及明确部分失败，见 [第三阶段报告](docs/stage-3-report.md)。
- 下一阶段：仅在单独授权后进行 R7 产品展示截图筛选及发布准备；不自动创建新分析任务或上传远程仓库。

## 架构

```mermaid
flowchart LR
  UI[Vue 3 四页面] -->|/api| API[FastAPI]
  API -->|应用独立账户| APP[(analyst_app)]
  API -->|只读账户，授权结构读取| DEMO[(analyst_demo)]
  PREVIEW[明确标注的 UI fixtures] --> UI
  ADMIN[手动确认的本机初始化脚本] --> APP
  ADMIN --> DEMO
```

当前 /api/analyze 需要 UUID request_id 和 question。数据库主键控制唯一执行权，完成或失败均缓存结果，处理中返回202；过期遗留请求标记 interrupted，不自动重试。历史详情读取保存快照，不重跑 SQL。配置或迁移缺失时安全拒绝。

0002仅新增 analysis_requests，不改旧表；R3-B 已在独立授权及备份后迁移至 0002。新环境执行前仍须独立确认目标、备份和迁移授权，见 [迁移说明](docs/stage-2-migration.md)；不要因阅读文档重复迁移已有环境。

## 项目结构

```text
backend/
  app/
    api/routes.py              # /api 路由
    core/                     # 环境变量与业务错误
    db/connection.py          # 分角色连接，短连接超时
    models/records.py         # 会话与分析记录模型
    schemas/api.py            # 前后端响应契约
    services/database.py      # 真实连接检测、授权结构读取
    services/qwen.py          # 单次结构化 Text-to-SQL
    services/sql_safety.py    # SQLGlot MySQL AST 白名单
    services/query.py         # 权限核验与受控只读查询
    services/analysis.py      # 持久化幂等与历史保存
    agent/workflow.py         # 最多两个查询的 StateGraph
    services/data_analysis.py # 受限 Pandas 与确定性统计
    services/charts.py        # 可信图表类型及字段绑定
    main.py                   # FastAPI 与统一异常处理
  alembic/                    # 应用库初始迁移
  tests/                      # API、数据一致性、写入边界测试
  requirements*.txt
  .env.example
frontend/
  src/
    api/  assets/  components/  data/  router/  stores/
    types/  utils/  views/
  e2e/                        # 浏览器交互、响应式验证与截图
  package.json / package-lock.json
database/
  init/                       # 本机隔离建库、账户与业务表
  seed/                       # 非覆盖式演示数据填充
  local_db.py                 # 初始化/填充共享目标检查
docs/
  windows-setup.md
  stage-1-report.md
  screenshots/
docker-compose.yml
```

Agent 模块为已实现的有界 StateGraph，不是空目录；未引入多 Agent、MCP 或工作流编辑器。

## Windows 快速启动：不需要数据库也能看界面

需要 Node.js 22.12+。源码要求 Python 3.11+，当前精确锁文件中的 NumPy 2.5.5 要求 Python 3.12+；R1 已使用独立 CPython 3.13.13 x64 验证全部锁定依赖。详细步骤见 [Windows 本地运行说明](docs/windows-setup.md)。

**环境隔离 R1 已通过：**本项目使用并行环境 `.venv-r1`，基础解释器为现有 Miniconda 的 CPython 3.13.13，不依赖 RAG-Knowledge。原有 `.venv` 保留，不用于下面的启动命令。68 项锁定依赖、196 项后端离线测试、Vite 5174 与 FastAPI 8002 的健康联调均已通过，见 [R1 报告](docs/environment-isolation-r1.md)。这些结果不代表真实数据库或模型验收通过。

本机环境已安装并验证依赖；服务是否运行应在启动前重新检查，不要根据历史验收记录重复创建环境或启动服务。下面仅供新克隆且环境不存在时使用；其他机器应将解释器路径替换为独立于其他项目的兼容解释器。本次文档归档不执行这些命令：

```powershell
$IndependentPython = 'D:\python123\yolov5_common_objects\miniconda3\python.exe'
if (Test-Path -LiteralPath '.venv-r1') { throw '.venv-r1 already exists; do not overwrite' }
& $IndependentPython -m venv .venv-r1
.\.venv-r1\Scripts\python.exe -m pip install -r backend\requirements-dev.lock.txt
if (-not (Test-Path -LiteralPath 'backend\.env')) { Copy-Item backend\.env.example backend\.env }
cd frontend
npm ci
```

仅在本项目后端未运行且已授权启动时，在根目录执行：

```powershell
.\.venv-r1\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8002
```

仅在前端未运行且已授权启动时，在 `frontend` 执行：

```powershell
npm run dev
```

前端地址为 [首页](http://127.0.0.1:5174)，`/api` 代理到 `127.0.0.1:8002`，启用 strictPort；后端提供 [接口文档](http://127.0.0.1:8002/docs) 和 [健康检查](http://127.0.0.1:8002/api/health)。R1-D 历史直连与代理健康检查均返回 200、JSON 一致，当时启动进程禁用了数据库及 Qwen 凭证，`ai_enabled=false`。后续 R5.6 使用独立验收进程加载实际配置完成分析链路，未重启该服务；这些历史结果不代表服务当前仍在运行。

## 环境变量

后端始终从 `backend/.env` 加载配置；系统环境变量优先。文件已加入 `.gitignore`，不要上传真实凭证。

| 变量 | 用途 |
| --- | --- |
| `MYSQL_HOST` / `MYSQL_PORT` | 本机测试默认 `127.0.0.1:3307`；容器内由 Compose 明确覆盖为 `mysql:3306`；不使用已有宿主机 3306 实例 |
| `APP_DB_NAME` / `DEMO_DB_NAME` | 固定 `analyst_app` / `analyst_demo`，防止误用其他库 |
| `APP_DB_USER` / `APP_DB_PASSWORD` | 独立应用账户，应用库读写及向上迁移 |
| `DEMO_DB_USER` / `DEMO_DB_PASSWORD` | `analyst_reader`，只授予五张演示业务表的 SELECT |
| `DEMO_SEED_USER` / `DEMO_SEED_PASSWORD` | `analyst_seed`，仅填充脚本使用，演示库 SELECT / INSERT |
| `MYSQL_ADMIN_USER` / `MYSQL_ADMIN_PASSWORD` | 仅手动初始化脚本使用；API 不使用管理员连接 |
| `CORS_ORIGINS` | JSON 数组，本地默认 `localhost:5174` / `127.0.0.1:5174`；Compose 使用网页端口 8082 |
| `QWEN_MODEL` / `QWEN_API_KEY` / `QWEN_BASE_URL` | 仅后端使用；R5.6 单次任务真实请求 2 次，本次文档归档新增 0 次 |

`backend/requirements-dev.lock.txt` 记录本次验证环境的精确依赖版本；`requirements.txt` 是运行依赖范围，`requirements-dev.txt` 是开发依赖入口。前端通过 `package-lock.json` 固定依赖。

## 初始化独立的本机 MySQL

**以下是新环境的手动步骤。R2/R3 已在独立授权下完成本机测试实例初始化、迁移和填充，已有环境不要重复执行。** 先确认目标 MySQL 是专用本机测试实例；已有同名数据库若无本项目标记，脚本会拒绝接管。不要将业务库改名或手工加标记以绕过检查。

在 `backend/.env` 填入管理员及三个专用账户的**四个不同密码**。新建专用账户名保留示例默认值。确认目标后，从根目录执行：

```powershell
.\.venv-r1\Scripts\python.exe database\init\bootstrap.py --confirm-local-demo
.\.venv-r1\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
.\.venv-r1\Scripts\python.exe database\seed\seed_demo.py --confirm-local-demo
```

- 初始化只建缺失表，不删除数据，不重置已有账户密码；MySQL DDL 不可事务回滚，遇到中途失败应检查已创建的对象再重跑。
- 填充仅在五张业务表全部为空时执行一个事务。已有任意业务数据则退出，不清空、不覆盖、不重复追加。
- 数据相对首次填充当天生成，包含当天在内的 90 个日期、四个类别、80 名模拟客户和不同状态订单。订单金额严格等于明细 `quantity × unit_price` 之和。
- 有效销售口径为 `status IN ('paid','completed')`；取消和待支付订单不计入销售额。金额单位人民币元。
- 重复执行不会刷新历史种子日期；需要新的演示数据周期时，应先单独确认新环境或数据重置方案。
- `_analyst_project` 是初始化目标标记，不向只读账户授权，也不通过结构 API 暴露。

## 可选 Docker Compose

Compose 提供隔离的 MySQL、FastAPI、Nginx/Vue 三个服务。数据库端口只绑定 `127.0.0.1:3307`，网页绑定 `127.0.0.1:8082`。容器后端仍连接 `mysql:3306`，Nginx 仍代理 `backend:8000`。独立 MySQL 容器已通过 R2 验收；backend/frontend 的完整 Compose 构建与容器联调仍未验证。R1 当时未启动容器，本次文档归档也不操作 Docker。

先配置 `backend/.env` 四个不同密码，并在根目录按顺序执行：

```powershell
docker compose --env-file backend/.env up -d mysql
# 等 MySQL 健康后，通过本机映射端口手动初始化。
$env:MYSQL_PORT = '3307'
.\.venv-r1\Scripts\python.exe database\init\bootstrap.py --confirm-local-demo --container-accounts
.\.venv-r1\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
.\.venv-r1\Scripts\python.exe database\seed\seed_demo.py --confirm-local-demo
Remove-Item Env:MYSQL_PORT
docker compose --env-file backend/.env up -d --build backend frontend
```

容器模式的专用账户需要在隔离容器网络内访问，因此显式使用 `--container-accounts` 创建 `%` Host 账户；原生本机模式默认只创建 `localhost` 账户。容器内管理员不提供给后端；凭证没有写入镜像。不执行 `down -v`，以保留演示数据。

## API

| 方法与地址 | 当前源码行为 |
| --- | --- |
| `GET /api/health` | 不连接数据库，stage: 3；ai_enabled只反映配置齐备，不代表在线验收 |
| `GET /api/database/status` | 真实状态，未配置/不可用/已连接；不返回凭证 |
| `GET /api/database/schema` | 读取五张授权表结构；未配置返回 503 |
| `POST /api/analyze` | 必填UUID request_id、question，可选session_id；执行单次安全查询或返回持久化缓存 |
| `GET /api/analysis-requests/{request_id}` | 查询原请求或处理中状态；超期标记中断，不启动工作 |
| `GET /api/history?search=&limit=30` | 按会话标题搜索，时间倒序，最多 100 条 |
| `GET /api/history/{uuid}` | 返回已保存报告快照，不执行其 SQL |

错误格式为 `{"error":{"code":"...","message":"..."}}`；参数错误另有 `fields`。不会返回驱动异常原文或请求中的密钥。后端连接检测/结构读取有网络读写超时，**这不等同于后续安全查询的 MySQL 执行超时机制**。

## 测试

```powershell
# 根目录：离线后端与数据脚本测试
cd backend
..\.venv-r1\Scripts\python.exe -m pytest -q
cd ..
# 仅生成迁移 SQL，绝不连接数据库
.\.venv-r1\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head --sql
cd frontend
npm run test
npm run build
npm run test:e2e
```

浏览器测试使用机器上已安装的 Microsoft Edge，常规 Playwright 使用 `.venv-r1` 及 `8002 / 5174`；它会启动或复用本机服务并访问 API，需另行确认测试范围与当前服务状态。本次文档归档不执行浏览器测试，也不重复其他已通过检查。`screenshots.spec.ts` 会更新文档截图。若本机没有 Edge，可将 Playwright 的 `channel` 改为自己安装的 Chromium 通道，并准备对应浏览器。

单元/API 测试使用离线测试替身及 SQLite 历史快照验证；早期浏览器证据虽连接本地 FastAPI，但未覆盖真实 MySQL/Qwen 报告。历史基础检查见 [第一阶段报告](docs/stage-1-report.md)、[第二阶段报告](docs/stage-2-report.md)及 [第三阶段报告](docs/stage-3-report.md)。后续真实 Agent 证据见 [R5 归档](docs/acceptance/R5/README.md)，指定真实报告的浏览器、图表及数据源证据见 [R6 归档](docs/acceptance/R6/README.md)。

第二阶段独立浏览器Mock：在frontend执行 npx playwright test -c playwright.stage2.config.ts，使用5174，所有根/api请求拦截为合成数据，不启动后端；测试端口须空闲，不可与目标开发前端同时运行。R1 本轮不执行浏览器测试。

## GitHub 展示

可公开范围包括源码、迁移、脚本、依赖锁文件及已审查的文档/示例截图；排除 `.env`、虚拟环境、运行日志、数据库备份、整个 `database/runtime/`、构建输出与缓存。展示时分别说明 R5 单次真实 Agent 验收与 R6 指定报告的真实浏览器验收范围，不将示例截图描述为真实模型结果。正式产品展示截图留待 R7 统一筛选；本次仅创建前端修复与文档两次本地提交，不创建远程仓库、不 push，不宣称 GitHub 正式发布完成。


## V0.3 多区块报告

请求仍复用同一个request_id。规则规划器支持趋势、最多Top5排名、分类占比中的最多两项；
例如“最近30天销售趋势和Top5商品”。不增加模型规划或摘要调用，每个区块最多一次Qwen。
所有查询逐条经过原SQL安全层及专用只读执行器。没有自动SQL自修复或无限循环。

新增analysis_sections、is_complete、planned_queries、completed_queries、agent_steps、
tool_counts和error.stage；原平铺结果映射首个成功区块，旧单结果客户端继续工作。
部分失败status=partial/is_complete=false，保留成功区块，错误阶段明确且不重试。
历史JSON保存全部区块，不需要新增迁移；已有本机实例在 R3-B 获独立授权后应用了 0002，新环境仍需单独授权。

Pandas只处理受限查询结果，缺失值不补零、不补造日期。指标及摘要由确定性计算得到；
模型不生成指标、Python或JavaScript。金额表格保留十进制字符串。
图表只允许受字段验证的line/bar/pie/donut，过多点、精度不适合、标签重复等退化表格。
LangGraph不使用外部checkpoint服务，并在执行上下文禁用远程追踪，不变更全局环境。

V0.3 历史验证：新增及受影响后端98例PASS、前端图表9例PASS、浏览器Mock6场景PASS、类型/构建PASS。
这些历史离线/Mock结果不等于真实MySQL或Qwen验收。测试记录见第三阶段报告；后续 R5.6 的真实验证单独见 R5 归档，不能混为同一批测试。
第三阶段浏览器命令：npx playwright test -c playwright.stage3.config.ts；仅使用临时Vite及API拦截。

# 安装与部署指南：Windows 开发及可选 Compose

[文档导航](README.md) · [数据库设计](database-design.md) · [迁移说明](stage-2-migration.md) · [已知限制](limitations.md)

以下是未来人工部署步骤，**R7.1 未执行下列安装、部署或服务命令**。已有本机环境的 R1—R6 通过结果不能证明新克隆、全新机器或完整 Compose 部署成功。现有环境不要重建虚拟环境、重复初始化、迁移、填充或重复启动服务。

## 1. 环境要求

| 组件 | 本项目依据 |
| --- | --- |
| Python | 精确锁文件需要 Python 3.12+；独立 CPython 3.13.13 x64 已验收。源码可用 3.11 语法不等于该版本能安装全部锁定依赖 |
| Node.js | Vite 7 工具链使用兼容版本，如 22.12+；前端 Dockerfile 使用 Node 24 构建 |
| MySQL | 配置为 MySQL 8.0；已有独立实例历史验收版本为 8.0.46 |
| Docker / Compose | 仅容器路径需要；已有 Engine/Compose 能力证据不代表完整应用镜像部署成功 |
| 模型 | 新分析需要 Qwen 兼容服务 Key；查看示例或恢复报告不要求重新调用模型 |

选择不依赖其他项目目录的解释器。保留已有 `.venv-r1`，旧 `.venv` 不作为当前入口。不改全局 PATH 或其他 Python 环境。

## 2. 端口与网络

| 位置 | 地址 | 含义 |
| --- | --- | --- |
| 开发网页 | http://127.0.0.1:5174 | Vite strictPort；/api 代理到 8002 |
| 开发后端 | http://127.0.0.1:8002 | FastAPI；/docs、/redoc、/openapi.json |
| 宿主机 MySQL | 127.0.0.1:3307 | 本项目独立实例入口，不使用已有 3306 |
| Compose 网页 | http://127.0.0.1:8082 | 宿主机 8082 → frontend:80 |
| Compose 内部 API | backend:8000 | Nginx /api 代理，无宿主机 8002 映射 |
| Compose 内部 MySQL | mysql:3306 | 后端容器入口，不能误填宿主机端口 3307 |

开发 CORS 默认允许 localhost/127.0.0.1 的 5174；Compose 覆盖为 8082。Nginx 仅代理 /api，网页 /docs 不是容器后端文档入口。端口占用应先确认归属，不自动停其他项目或让 Vite 换端口。

## 3. 仅为新环境安装

从项目根目录执行，先替换解释器占位符。现有环境跳过本节，不覆盖已有 `.venv-r1` 或 `.env`。

```powershell
if (Test-Path -LiteralPath '.venv-r1') { throw 'Environment already exists; inspect before proceeding' }
& '<独立Python可执行文件路径>' -m venv .venv-r1
.\.venv-r1\Scripts\python.exe -m pip install -r backend\requirements-dev.lock.txt
if (-not (Test-Path -LiteralPath 'backend\.env')) { Copy-Item backend\.env.example backend\.env }
Push-Location frontend
npm ci
Pop-Location
```

requirements-dev.lock.txt 是已验证环境的精确版本快照；requirements.txt 是运行范围，requirements-dev.txt 是开发入口。Docker 后端当前安装 requirements.txt，不使用开发锁，不能宣称所有构建完全可重复。无需激活 PowerShell 脚本，直接调用环境内 python.exe 即可。

## 4. 本地配置

依据 [模板](../backend/.env.example) 和 [Settings](../backend/app/core/config.py)。真实 `.env` 被 Git 忽略。下面全为占位符，必须替换，四个密码互不相同，不直接使用占位字符串。

```dotenv
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3307
APP_DB_NAME=analyst_app
APP_DB_USER=analyst_app_user
APP_DB_PASSWORD="<APP_PASSWORD>"
DEMO_DB_NAME=analyst_demo
DEMO_DB_USER=analyst_reader
DEMO_DB_PASSWORD="<READER_PASSWORD>"
DEMO_SEED_USER=analyst_seed
DEMO_SEED_PASSWORD="<SEED_PASSWORD>"
MYSQL_ADMIN_USER=root
MYSQL_ADMIN_PASSWORD="<ADMIN_PASSWORD>"
QWEN_MODEL=qwen-plus
QWEN_API_KEY="<QWEN_API_KEY>"
QWEN_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
CORS_ORIGINS=["http://localhost:5174","http://127.0.0.1:5174"]
```

只看示例可保留模板空凭证；历史需要 app 凭证，真实数据源需要 reader，新分析另需 Qwen Key。管理员和 seed 仅用于独立脚本。系统环境变量优先于 `.env`；Settings 有缓存，修改后须在明确范围内重新启动自己负责的进程才能加载，不能假定凭证热更新。

| 参数 | 默认与范围 |
| --- | --- |
| QWEN_TIMEOUT_SECONDS | 25，1—60 秒 |
| QWEN_MAX_OUTPUT_TOKENS | 1200，128—2048；不是总 Token 或费用硬上限 |
| QUERY_TIMEOUT_MS | 3000，100—10000 毫秒 |
| QUERY_MAX_ROWS | 200，1—1000 |
| QUERY_MAX_RESULT_CHARS | 200000，1000—1000000；Settings 支持，模板未显式列出 |
| ANALYSIS_LEASE_SECONDS | 180，120—600 秒，绝对租约 |

Compose 的 `--env-file` 用于插值，不会把整个文件自动传进 backend。只有 environment 显式列出的值会覆盖容器设置；输出 Token、结果字符数、租约当前使用容器内默认值，不能假定宿主机 `.env` 改动自动同步这些值。本轮不修改配置。

## 5. 初始化、迁移与模拟数据

仅在新建、已核对且获准写入的专用本机实例执行。确认 127.0.0.1:3307 身份、同名对象归属、账户和备份；未知库/账户或非空业务数据先人工核查。脚本检查 loopback、库名、账号，但不锁死端口 3307；Alembic 不自动检查项目归属标记，不能省略人工目标核对。

原生本机初始化：

```powershell
.\.venv-r1\Scripts\python.exe database\init\bootstrap.py --confirm-local-demo
```

独立 Docker MySQL 从宿主机经 3307 初始化，显式允许容器 Host 账号：

```powershell
.\.venv-r1\Scripts\python.exe database\init\bootstrap.py --confirm-local-demo --container-accounts
```

两条命令是不同场景的选择，不连续执行。bootstrap 建两库、标记、五张空业务表、缺失账户并 GRANT；不建应用记录表、不重置已有密码，但并非无副作用检查。已有无归属数据库会拒绝接管，不得改标记绕过。

备份验证、revision 和已有对象核对后，使用 app 账户迁移，再确认五表全空才填充：

```powershell
.\.venv-r1\Scripts\python.exe -m alembic -c backend\alembic.ini current
.\.venv-r1\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade 0002
.\.venv-r1\Scripts\python.exe database\seed\seed_demo.py --confirm-local-demo
```

每步成功后再执行下一步，不是可盲目整段运行的重试脚本。已有实例历史 revision=0002 且已填充，不重复执行。备份和 DDL 异常边界见[迁移说明](stage-2-migration.md)。

seed 用专用账号单事务写五表；任意业务表非空即跳过，不清空、不追加。订单覆盖首次执行本机 date.today() 起算、含当天的 90 天；客户明确为“演示客户”。MySQL CURDATE() 按会话时区，DATETIME 无时区，统计应明确边界。历史参考日期和金额不是未来任意播种日期都应复现的固定常量。

## 6. 本地启动

先现场确认服务状态，历史 PASS 不代表当前进程仍在。只在端口空闲且获准时，从根目录启动：

```powershell
.\.venv-r1\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8002
```

另一个终端进入 frontend：

```powershell
npm run dev
```

网页入口 5174。健康接口不连接数据库，ai_enabled 不是在线认证或业务验收结论。退出时只停止自己启动的进程，不操作其他项目或删除数据库资源。

## 7. 可选 Docker Compose

[Compose](../docker-compose.yml) 声明项目 ai-data-analyst、mysql:8.0、卷 analyst_mysql，默认资源加项目名前缀；浮动 tag 不保证未来摘要与历史实例相同。它不会自动 bootstrap、迁移或填充。

同名资源和端口检查通过、取得授权后，由根目录操作：

```powershell
docker compose -f .\docker-compose.yml -p ai-data-analyst --env-file .\backend\.env config --quiet
docker compose -f .\docker-compose.yml -p ai-data-analyst --env-file .\backend\.env up -d --no-deps mysql
```

等待健康后，从宿主机按第 5 节初始化；不要在 MYSQL_HOST=mysql 的容器配置下调用 loopback 专用脚本。数据库阶段完成后，才在独立授权范围内启动应用：

```powershell
docker compose -f .\docker-compose.yml -p ai-data-analyst --env-file .\backend\.env up -d --build backend frontend
```

容器是 Python 3.12、Node 24 构建、Nginx 1.28 服务，网页入口 8082。现有验收覆盖独立 MySQL 和本机应用链路，**完整 backend/frontend 镜像构建与 Compose 联调仍 NOT_VERIFIED**。不执行 down -v 或删卷；导出校验不等于恢复演练。

## 8. 常见问题

| 现象 | 核对方向 |
| --- | --- |
| 首页可看，API 不可用 | 检查 8002、Vite /api 或 Nginx backend:8000；示例可显示不证明真实连接 |
| 待配置 / 无法连接 | 分别核对密码是否存在、目标端口与 reader 授权，不输出凭证或连接字符串 |
| 历史 503 | app 与 reader 凭证不同；核对应用迁移，不重跑分析代替恢复 |
| ai_enabled=true 仍失败 | 该标志不测试数据库登录、模型认证、Schema 或业务语义 |
| 数据源正常但分析拒绝权限 | 执行器另核角色、完整授权与基表，不擅自扩大 GRANT |
| processing / 请求超时 | GET 原 request_id；过期会 interrupted，不自动新建 ID 重试 |
| HTTP 200 但 partial/failed | 检查业务状态、error.stage 及成功区块 |
| 端口已占用 | 先确定归属，不自动停止其他项目、改端口或重复启动 |
| 种子跳过 / 日期不同 | 非空保护及首次播种日期是预期行为，不清表重填凑参考值 |
| 迁移异常 | 保留现场，不自动 downgrade、stamp、删表或重跑 |
| 激活脚本被限制 | 直接调用环境内 python.exe，不改全局执行策略 |

完整限制见[专题](limitations.md)。R7.1 只核对文档命令，不能描述为完成了全新环境部署。

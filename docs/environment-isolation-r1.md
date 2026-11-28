# AI Data Analyst R1 环境隔离验收报告

> 历史记录：本页进度表和运行状态属于 R1 验收时快照，不表示当前服务在运行，也不覆盖后续阶段。当前状态与 R2—R6 证据入口见[交付文档](README.md)及[验收总结](testing-acceptance.md)。

Git 基线：`3c7cff99c3188d9a96b1213bea24bdd94b9e7669`。验收日期：2026-11-22。

**R1：环境隔离与健康联调 PASS。** 独立环境、端口配置、前端访问和健康代理已完成；真实 MySQL、Qwen 和业务分析验收不包含在该结论中。

## 项目进度

| 阶段 | 状态 |
| --- | --- |
| V0.1 | 已完成 |
| V0.2 | CODE_COMPLETE / OFFLINE_PASS |
| V0.3 | CODE_COMPLETE / OFFLINE_PASS |
| R1 | 环境隔离与健康联调 PASS |
| R2 | 真实 MySQL 验收 NOT_VERIFIED |
| R3—R6 | 真实业务验收 NOT_VERIFIED |

## 配置与隔离边界

| 用途 | 配置 | 验证结果 |
| --- | --- | --- |
| Vite 开发服务 | `127.0.0.1:5174`，`strictPort: true` | 运行与四页面访问 PASS |
| Vite API 代理 | `/api → http://127.0.0.1:8002`，保留原路径 | 健康接口代理 PASS |
| FastAPI 本地服务 | `127.0.0.1:8002`，单进程、无 reload | 唯一一次受控启动 PASS |
| 原生 CORS | `localhost:5174`、`127.0.0.1:5174` | 配置及健康响应 PASS |
| Docker 网页宿主机入口 | `127.0.0.1:8082 → frontend:80` | PASS_STATIC，未启动容器 |
| 宿主机访问演示 MySQL | `127.0.0.1:3307` | PASS_STATIC，未连接 |
| 容器内访问 MySQL | `mysql:3306` | 保留 Compose 显式配置 |
| 容器内 Nginx → 后端 | `backend:8000` | 保留原配置和 Dockerfile |
| 数据库名 | `analyst_app`、`analyst_demo` | 保持原设计 |

没有将宿主机 3307 误写为容器内部端口，也没有改动 RAG-Knowledge 的端口。R1 不连接已有宿主机 3306 实例。

## R1-B：独立 Python 与锁定依赖

复用已有解释器 `D:\python123\yolov5_common_objects\miniconda3\python.exe`，实测为 CPython 3.13.13 x64。没有安装新的 Python，没有更改 PATH、系统关联或基础环境。

新环境为 `D:\Python AI 数据库智能分析 Agent\.venv-r1`，实际可执行文件为其 `Scripts\python.exe`：

- `sys.base_prefix` 指向上述 Miniconda，解释器、`sys.path` 不再引用 RAG-Knowledge。
- 关闭 system site packages 和 user site packages；应用依赖来自本项目新环境。
- 原有 `.venv` 保留；旧环境、Miniconda 基础环境和 YOLO 环境的文件元数据复核一致。
- 68 项项目依赖全部按现有锁文件安装，版本无升级；`pip check` PASS。
- FastAPI、LangGraph、Pandas、NumPy、SQLAlchemy、SQLGlot 导入及必要基本操作 PASS。
- 新环境后端离线测试 **196 PASS，1 项 Docker 配置用例按当轮授权边界排除**；保留原有 socket 断网保护。
- 首次 pip 引导和测试遇到 Windows 沙箱临时目录权限限制，使用获准的本地权限完成；没有修改源码、测试或锁定版本来规避错误。

锁文件仍为 `backend/requirements-dev.lock.txt`，SHA-256：

`86049a8fb121cf08e996177c117fe79c8038427c64f51dc65c3e1f7a0a054dda`

当前 NumPy 固定版本要求 Python 3.12+，3.13.13 已实测通过。新环境仍依赖上述 Miniconda 基础目录，应保留它；不要将虚拟环境目录复制或改名来切换解释器。

## R1-C：Vite 端口与页面

经用户明确授权，仅修改本项目 Vite 配置并触发其自动重载，开发端口从 5173 切换为 5174，代理从 8000 切换为 8002。

六项配置检查 PASS：Vite 语法、IPv4 loopback、5174 strictPort、8002 代理、后端 CORS、模板 CORS。四个页面 `/`、`/analysis`、`/datasource`、`/history` 返回 200、正常渲染，无 JavaScript 异常；浏览器检查拦截了 API 请求，不触发数据库或模型。没有修改页面、路由或业务功能。

## R1-D：唯一受控启动与健康联调

检查确认 `create_app()` 不会连接数据库、执行迁移或调用 Qwen，`/api/health` 仅读取配置。使用新环境启动一次 FastAPI；启动进程内禁用应用/演示库密码和 Qwen 凭证，并关闭远程追踪，没有修改真实 `.env`。

| 请求 | 结果 |
| --- | --- |
| `GET http://127.0.0.1:8002/api/health` | 200，application/json |
| `GET http://127.0.0.1:5174/api/health` | 200，JSON 与直连一致 |
| CORS | `Access-Control-Allow-Origin: http://127.0.0.1:5174` |

响应为 `status=ok`、`service=AI Data Analyst`、`version=0.3.0`、`stage=3`、`ai_enabled=false`。该结果证明服务和代理健康，不代表数据库或模型可用。

验收时服务 PID 为 16640，启动器 PID 为 48656。启动记录为一次，日志没有 ERROR 或 Traceback；服务按授权保留运行。Vite 和 RAG-Knowledge 8080/8081 对应的进程及启动时间未变。没有调用其他业务接口或测试分析任务。

## 本地 Git 归档范围

提交信息：`chore: isolate AI Data Analyst development environment`。

提交配置、模板、环境隔离测试和稳定文档，不提交环境或运行产物。主要文件为：

- `.gitignore`
- `backend/app/core/config.py`、`backend/.env.example`
- `docker-compose.yml`
- `frontend/vite.config.ts`、`frontend/playwright.config.ts`
- `backend/tests/test_api.py`、`backend/tests/test_environment_isolation.py`
- `README.md`、`docs/windows-setup.md`、本报告

归档时同步过时的暂缓说明，并使启动与浏览器测试命令使用 `.venv-r1`。本次仅复用上述已有 PASS 证据，不重复构建、测试、健康请求、安装或服务操作。

本机详细证据位于 `.venv-r1/_r1b/R1-B-report.json`、`.venv-r1/_r1d/R1-D-report.json`。这些 JSON、安装包、日志及临时文件均留在被 Git 忽略的环境目录，不随源码提交。

## 保留边界

- RAG-Knowledge 未修改；旧 Python 环境及现有运行服务保持原状。
- 没有创建或操作 MySQL/Docker 环境、账户、迁移或种子数据，没有真实 Qwen 调用。
- 不推送、不创建远程仓库或标签，不重写 Git 历史。
- 下一阶段须另行授权；R2 及 R3—R6 保持 NOT_VERIFIED。

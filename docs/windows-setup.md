# Windows 本地运行说明

## 只看界面

R1 已使用独立的 CPython 3.13.13 x64 创建 `.venv-r1`，68 项锁定依赖安装及 196 项后端离线测试通过。原有 `.venv` 保留，不用于本说明的命令。无需 MySQL 或 API Key，也可以查看示例 UI，见 [R1 报告](environment-isolation-r1.md)。

端口：Vite `127.0.0.1:5174`、FastAPI `127.0.0.1:8002`、Docker 网页配置 `8082`、宿主机访问演示 MySQL 配置 `3307`。Vite `/api` 已代理到 `8002`，strictPort 已启用。R1-D 直连及代理 `/api/health` 均为 200，CORS 正确；Docker 和真实数据库尚未运行验收。

现有 Vite 和 FastAPI 已运行，本次提交不重启或重新启动它们。以下仅供未来服务未运行且已取得启动授权时，在两个 PowerShell 窗口分别执行：

```powershell
# 窗口一
Set-Location -LiteralPath 'D:\Python AI 数据库智能分析 Agent'
.\.venv-r1\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8002
```

```powershell
# 窗口二
Set-Location -LiteralPath 'D:\Python AI 数据库智能分析 Agent\frontend'
npm run dev
```

访问 <http://127.0.0.1:5174>。四个页面已经在 R1-C 验证可访问，示例报告仍明确标注。R1-D 后端进程将数据库和 Qwen 凭证设为空，健康响应的 `ai_enabled=false` 是预期结果；不要将健康通过视为真实分析验收。

已验证的新环境解释器为 `D:\Python AI 数据库智能分析 Agent\.venv-r1\Scripts\python.exe`，基础解释器为 `D:\python123\yolov5_common_objects\miniconda3\python.exe`。没有安装新的 Python，也没有修改 Miniconda 基础环境或 YOLO 环境。保留该 Miniconda 基础目录；不要把旧 `.venv` 复制到新环境，不要使用当前指向另一项目的 `py -3.12`。新克隆时按 README 选择兼容的独立解释器创建环境；本次提交不安装任何依赖。

## 配置真实本机演示库

以下为未来独立授权后的数据库步骤，R1 禁止执行初始化、迁移、填充或连接检查。

1. 确认 MySQL 8.0 的目标实例是独立本机测试环境，宿主机入口为 `127.0.0.1:3307`，没有待保护的同名业务库。不得连接已有宿主机 `3306` 实例。
2. 复制 `backend/.env.example` 为 `backend/.env`，填入管理员和三个专用账户的四个不同密码。包含 `#` 等特殊字符时按 dotenv 语法加引号。
3. 保持数据库名 `analyst_app`、`analyst_demo`，专用账户名保持默认。本机 `.env` 使用 `MYSQL_HOST=127.0.0.1`、`MYSQL_PORT=3307`；容器后端由 Compose 覆盖为 `MYSQL_HOST=mysql`、`MYSQL_PORT=3306`，不要把宿主机映射端口写进容器连接配置。
4. 执行根目录 README 的初始化、Alembic 迁移、种子填充三个命令。每个命令成功后再执行下一个。
5. 使用 Ctrl+C 停止自己启动的 FastAPI，再启动，以读取新配置。进入数据源页面点「重新检测」，关闭示例结构开关后查看真实结构。

脚本不会重置已有密码。初始化遇到「unowned database」或已有专用账户冲突时，先核对实例与对象来源，不要手动删除库或绕过目标标记。

本项目未在开发过程中连接真实 MySQL，账户权限、迁移在线执行和真实数据读取仍需按阶段报告验证。没有真实数据库配置时，历史 API 返回 503；界面不将它伪装为「数据库中没有记录」。

## 常见问题

| 现象 | 检查方式 |
| --- | --- |
| 首页能看，但提示后端不可用 | 后端健康地址为 <http://127.0.0.1:8002/api/health>，代理健康地址为 <http://127.0.0.1:5174/api/health>；分析、数据库等接口不属于 R1 健康验收范围 |
| 数据源显示待配置 | 检查 `backend/.env` 的 `DEMO_DB_PASSWORD` 是否填写 |
| 数据源显示无法连接 | 检查 MySQL 服务、主机、端口、只读账户和授权；页面不显示驱动错误或密码 |
| 历史报告读取失败 | 应用凭证与演示库凭证不同；检查应用库迁移是否完成 |
| POST /api/analyze 返回配置错误 | 当前第三阶段源码要求独立数据库与模型配置；R1 不执行真实分析 |
| PowerShell 禁止激活脚本 | 无需改执行策略，直接调用 `.venv-r1\Scripts\python.exe` |
| 端口 5174 被占用 | Vite 使用 strictPort；已有服务正常时无需重复启动，不要同时运行占用 5174 的阶段浏览器测试 |
| Python 安装时报临时目录权限错误 | 使用有写入权限的终端安装到项目虚拟环境；Codex 沙箱内某些子进程需要工具审批 |

## 结束运行

需要结束自己启动的服务时，在对应终端按 Ctrl+C。R1-D 的后台进程与日志信息保存在本机 `.venv-r1/_r1d`，不纳入 Git。本次提交不停止、重启或迁移现有服务，也不操作 Docker。

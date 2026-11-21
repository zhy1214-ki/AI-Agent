# Windows 本地运行说明

## 只看界面

本工作区已经创建 `.venv` 并安装前后端依赖。无需 MySQL 或 API Key，也可以查看第一阶段 UI。

在两个 PowerShell 窗口分别运行：

```powershell
# 窗口一
Set-Location -LiteralPath 'D:\Python AI 数据库智能分析 Agent'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

```powershell
# 窗口二
Set-Location -LiteralPath 'D:\Python AI 数据库智能分析 Agent\frontend'
npm run dev
```

访问 <http://127.0.0.1:5173>。四个入口分别为首页、分析工作台、数据源和历史报告。查看报告卡片时，页面会明确显示「界面示例」。向后端提交问题会显示第一阶段尚未接入 AI 的说明。

在新克隆的工作区先按根目录 README 安装依赖。本机默认 `python` 为 3.9，不符合项目要求，应使用现成的 `.venv\Scripts\python.exe`。新建环境时用 `py -0p` 查看可用 Python，选择 3.11 或以上版本。

## 配置真实本机演示库

1. 确认 MySQL 8.0 的目标实例是独立本机测试环境，没有待保护的同名业务库。
2. 复制 `backend/.env.example` 为 `backend/.env`，填入管理员和三个专用账户的四个不同密码。包含 `#` 等特殊字符时按 dotenv 语法加引号。
3. 保持数据库名 `analyst_app`、`analyst_demo`，专用账户名保持默认。初始化脚本拒绝其他库名、账户名及非 loopback 主机。
4. 执行根目录 README 的初始化、Alembic 迁移、种子填充三个命令。每个命令成功后再执行下一个。
5. 使用 Ctrl+C 停止自己启动的 FastAPI，再启动，以读取新配置。进入数据源页面点「重新检测」，关闭示例结构开关后查看真实结构。

脚本不会重置已有密码。初始化遇到「unowned database」或已有专用账户冲突时，先核对实例与对象来源，不要手动删除库或绕过目标标记。

本项目未在开发过程中连接真实 MySQL，账户权限、迁移在线执行和真实数据读取仍需按阶段报告验证。没有真实数据库配置时，历史 API 返回 503；界面不将它伪装为「数据库中没有记录」。

## 常见问题

| 现象 | 检查方式 |
| --- | --- |
| 首页能看，但提示后端不可用 | 检查窗口一是否正在运行；打开 <http://127.0.0.1:8000/api/health> |
| 数据源显示待配置 | 检查 `backend/.env` 的 `DEMO_DB_PASSWORD` 是否填写 |
| 数据源显示无法连接 | 检查 MySQL 服务、主机、端口、只读账户和授权；页面不显示驱动错误或密码 |
| 历史报告读取失败 | 应用凭证与演示库凭证不同；检查应用库迁移是否完成 |
| POST /api/analyze 返回 501 | 第一阶段的预期行为，Qwen 与 SQL 安全执行尚未开发 |
| PowerShell 禁止激活脚本 | 无需改执行策略，直接调用 `.venv\Scripts\python.exe` |
| 端口 5173 被占用 | Vite 使用 strictPort，不自动换端口；检查占用，不要终止不属于本项目的进程 |
| Python 安装时报临时目录权限错误 | 使用有写入权限的终端安装到项目虚拟环境；Codex 沙箱内某些子进程需要工具审批 |

## 结束运行

在自己启动的两个终端按 Ctrl+C。可选容器使用 `docker compose --env-file backend/.env stop` 停止服务并保留卷。第一阶段交付后不保留测试服务后台进程。

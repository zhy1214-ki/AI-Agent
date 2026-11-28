# 第一阶段交付报告

> 历史记录：本页描述第一阶段当时的实现与验证范围，含旧接口状态。当前设计和后续真实验收请从[交付文档](README.md)与[验收总结](testing-acceptance.md)查阅；下文历史结论不改写。

日期：2026-11-20（Asia/Hong_Kong）

状态：**第一阶段源码与 UI 已完成，离线及本地浏览器检查通过；真实 MySQL 在线检查待配置。未进入第二阶段，未达到 V1.0 最终验收。**

## 完成内容

| 第一阶段要求 | 交付结果 |
| --- | --- |
| Python 后端初始化、基础服务 | FastAPI、环境配置、统一异常、CORS、请求日志、OpenAPI；启动不连接数据库 |
| Vue 3 初始化、主题、导航 | Vue / TS / Vite / Pinia / Router / Axios；顶部导航、浅色蓝紫主题、手机菜单 |
| AI 探索首页 | 自然语言输入、Enter / Shift+Enter、四个快捷问题、报告示例、真实数据源状态 |
| 分析工作台 | 明确的示例标记、不同数量指标、ECharts、明细、SQL 高亮抽屉与复制、加载与错误状态 |
| 数据源中心 | 真实连接检测、授权结构接口、表搜索、结构抽屉；示例结构必须手动开启 |
| 历史报告画廊 | 卡片、标题搜索、倒序、空态；真实历史接口读取保存快照，不重新执行 SQL |
| 路由与接口封装 | 四条主路由、404、统一 TS 类型、Axios 错误处理 |
| MySQL 配置 | 固定两库、不同用途账户、隐藏密码、不返回连接字符串、网络连接读写超时 |
| 迁移与演示数据脚本 | Alembic 两表初始迁移；独立本机建库/授权；90 天业务数据、金额与关联一致 |
| 启动与可选部署 | Windows 文档、依赖锁文件、Dockerfile / Nginx / Compose 配置 |

本阶段没有真实 Agent 执行过程，因此只显示「正在提交分析请求」或「正在读取已保存报告」。没有用定时器模拟理解、生成 SQL、查询等阶段。`/api/analyze` 真实返回 501，页面展示后端说明，不回退到示例数据。

## 实际新增文件

目录原本为空，下列均为本次新增源码/交付文件，没有覆盖已有代码。虚拟环境、依赖、构建输出、缓存与浏览器测试临时结果已忽略。

```text
.gitignore
README.md
docker-compose.yml
backend/
  .env.example
  .dockerignore
  Dockerfile
  requirements.txt
  requirements-dev.txt
  requirements-dev.lock.txt
  pytest.ini
  alembic.ini
  alembic/env.py
  alembic/script.py.mako
  alembic/versions/0001_application_tables.py
  app/__init__.py
  app/main.py
  app/api/routes.py
  app/core/config.py
  app/core/errors.py
  app/db/connection.py
  app/models/records.py
  app/schemas/api.py
  app/services/database.py
  tests/test_api.py
  tests/test_database_setup.py
database/
  local_db.py
  init/bootstrap.py
  init/demo_schema.sql
  seed/seed_demo.py
frontend/
  .dockerignore
  Dockerfile
  nginx.conf
  index.html
  package.json
  package-lock.json
  tsconfig.json
  vite.config.ts
  vitest.config.ts
  playwright.config.ts
  public/favicon.svg
  src/App.vue
  src/main.ts
  src/api/index.ts
  src/assets/style.css
  src/components/QuestionInput.vue
  src/components/ChartView.vue
  src/components/ReportCard.vue
  src/components/SqlDrawer.vue
  src/data/examples.ts
  src/router/index.ts
  src/stores/workspace.ts
  src/stores/workspace.test.ts
  src/types/index.ts
  src/utils/chart.ts
  src/utils/chart.test.ts
  src/utils/format.ts
  src/views/HomeView.vue
  src/views/AnalysisView.vue
  src/views/DatasourceView.vue
  src/views/HistoryView.vue
  src/views/NotFoundView.vue
  e2e/workspace.spec.ts
  e2e/screenshots.spec.ts
docs/
  windows-setup.md
  stage-1-report.md
  screenshots/home.png
  screenshots/analysis.png
  screenshots/datasource.png
  screenshots/history.png
  screenshots/home-mobile.png
```

## 测试结果

| 验证 | 结果与证据范围 |
| --- | --- |
| 后端 API + 数据脚本测试 | **27 个用例通过**。首轮全量 26 个通过；新增已有库保护用例后，数据脚本组 10 个通过；UTC 时间修正后，历史快照用例单独回归通过。已通过且未变化的用例未重复跑 |
| 前端单元测试 | **9/9 通过**：四类图表转换、字段校验、不透传模型代码、行数上限、空结果，以及数据源并发检测等待 |
| 前端 TypeScript + Vite | **通过**，产物在 `frontend/dist`，构建输出未纳入源文件 |
| 本地 Edge 浏览器 | **7/7 通过**：问题提交真实 501、换行、报告示例/SQL 抽屉、历史搜索/真实模式、数据源/结构预览、手机导航/无横向溢出、404 返回、四页面截图 |
| Alembic 离线 SQL | `upgrade head --sql` **通过**，输出 MySQL 两表、外键、索引与版本表，不连接数据库 |
| 初始化/填充无确认参数 | 两个脚本均明确拒绝写入并退出，未连接数据库 |
| 已有非本项目数据库保护 | 离线测试验证检查失败发生在任何 DDL/写入之前；不是线上数据库验收 |
| Compose 配置 | `docker compose config --quiet` **通过**；仅使用配置验证专用占位值，未启动容器 |
| 视觉检查 | 已实际打开桌面四页面与手机首页截图；修复首页手机装饰背景溢出、桌面多余菜单按钮和标题排布问题 |

后端测试验证还包括：空白/超长问题与未知请求字段、UUID 与 limit 校验、未配置连接状态、统一 503、异常信息不泄露凭证、历史标题按字面搜索、倒序、快照读取、UTC 时间、仅本机来源 CORS、种子金额及外键一致性、四类订单状态、90 天日期覆盖、非本机写入拒绝。

图表只从预定义字段构造选项，不执行 JavaScript 或 HTML formatter；SQL 高亮使用 Vue 文本节点，不直接渲染不可信 HTML。示例 SQL 从未执行。

### 已知非阻断提示

- 当前 Starlette 对 TestClient 使用 `httpx` 有弃用提示，测试可运行；锁文件保留了本次通过的版本。
- ECharts 构建分包约 556 kB（gzip 约 190 kB），触发 Vite 默认体积提示；未通过提高告警阈值隐藏。Element Plus 已按需导入，其 JS 包约 288 kB。
- 首次沙箱执行构建被 Windows 阻止 esbuild 子进程，使用工具审批后的本地构建通过。最初 pytest 的失败缓存目录已清理。

## 未验证项与边界

- 当前没有项目数据库凭证，没有创建/修改任何真实 MySQL 数据库或账户。
- 尚未验证 MySQL 在线迁移、真实结构读取、真实历史读取、种子实际落库、只读账户拒绝写入。
- 容器镜像构建、MySQL 容器与完整 Compose 联调未执行。
- 当前没有 Qwen 配置，未调用任何模型。SQLGlot 校验、数据库查询执行超时、提示词注入防护、LangGraph 与真实报告保存属于后续阶段，不能以本次测试代替验收。
- 本地接口面向单机开发，没有身份认证；服务默认绑定 loopback。未部署到公网。
- 没有执行 git push、远程发布，未重启或停止已有服务。本次 Playwright 自行启动的测试服务在结束后清理。

## 下一阶段计划（等待后续指令，未自动执行）

1. 确认并配置独立本机 MySQL、演示账户和 Qwen 配置；在线验证授权与初始化结果。
2. 实现真实 Schema 工具与 Qwen Text-to-SQL，保持模型输出不可信。
3. 实现 SQLGlot AST/全部引用校验、授权字段与表、行数限制、危险函数拒绝和 MySQL 查询执行超时。
4. 验证真实只读账户无法写入，再以真实问题进行第二阶段联调；明确区别离线安全测试与真实数据库/模型测试。

第三、四、五阶段继续按原提示词顺序实施。最终复合问题「最近 30 天趋势及销售额最高五个商品」尚未实现或验收。

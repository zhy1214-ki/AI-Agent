# 第二阶段核心后端交付报告

> 历史记录：本页的“本轮”“未验证”指第二阶段交付时状态，不是当前部署现状。当前功能、迁移与后续验收见[交付文档](README.md)；保留下文原始阶段记录。

日期：2026-11-21（Asia/Hong_Kong）。源码版本0.2.0，未提交Git。
结论：第二阶段实现及离线验收PASS；真实MySQL、真实Qwen及真实端到端NOT_VERIFIED。
本轮真实模型请求0次，真实MySQL连接/写入0次，在线迁移0次，账户权限变更0次。
没有重启既有服务、操作Docker、开发LangGraph或执行Git提交/远程操作。

## 1. 实际功能与安全边界

- Qwen：HTTPX单次请求，retries=0、禁用环境代理和重定向跟随，模型/Base URL可配置，
  超时默认25秒、输出上限1200Token；Key仅从后端Settings读取，异常不返回提供商原文。
- SQLProposal严格验证answerable/sql/explanation；拒绝截断、多余字段、不一致类型与输出。
  不自动调用模型修复SQL，无循环或自动重试。
- Text-to-SQL使用真实授权Schema、关联及订单/金额/日期口径。先核验权限避免无效付费，
  再生成SQL、AST校验；执行连接再次核验权限和实际Schema。
- SQLGlot 28.10.1使用MySQL方言、节点/函数白名单，遍历子查询/CTE的真实物理来源，
  严格解析表/字段、展开星号并生成新SQL，不执行模型原始字符串。
- 拒绝DML/DDL、多语句、跨库、未知表字段、会话变量、文件输出、锁、危险/未知函数、
  注释/hint、递归CTE、其他未经批准特性；无法判断即拒绝。
- AUTHORIZED_COLUMNS固定为批准业务字段，新加物理字段不会自动进入模型或查询范围。
- 执行器只使用analyst_reader。验证CURRENT_USER、DATABASE、CURRENT_ROLE、
  mandatory_roles、全量SHOW GRANTS、基表类型；拒绝任何角色（含未激活）、
  全局SELECT、数据库通配/额外权限、视图及无法识别或无法读取的授权。
- SHOW GRANTS采用服务器授权文本严格语法；正则仅用于该元数据，不替代模型SQL的AST检查。
- 同一执行连接设置MySQL只读事务、MAX_EXECUTION_TIME；LIMIT默认200、硬上限1000，
  结果字符上限默认200000，总是回滚并关闭，不回退应用/管理员账户。
- 拒绝NO_BACKSLASH_ESCAPES；批准SQL通过exec_driver_sql执行，避免冒号字面量被当绑定参数。
- Decimal保持精确字符串，日期序列化，非有限浮点转null。成功结果保存历史快照；
  摘要仅说明查询行数，没有冒充第三阶段AI洞察或编造图表。

## 2. 幂等与中断恢复

新增analysis_requests，request_id为数据库主键、analysis_id唯一。
请求预留事务提交后才开始工作；并发重复POST只有一个执行者，同ID不同问题/会话返回409。
已成功或失败请求返回原缓存；处理中返回202，不启动第二次模型或SQL。
缓存与成功历史快照在同一事务提交；事务失败不留下没有历史的成功缓存。
租约默认180秒，状态读取时将过期processing转为interrupted，不重新抢占或自动重发。
晚到执行者必须通过状态/租约条件更新，不能覆盖终态。重启从DB恢复，不依赖内存锁。
数据库提交结果未知时先GET原request_id，不自动生成新ID重试。

前端只有主动提交生成UUID并POST；页面导航复用已发请求Promise。
刷新或直接打开request_id页面只GET；旧question路由只填充输入，不自动提交。
处理中禁用输入/提交并允许手动GET状态；网络失败提示核对原请求，未加自动重试。
原布局和示例保留；Nginx仅配置超时及proxy_next_upstream off，本轮未reload或部署。

## 3. 接口契约与扩展

POST /api/analyze：
~~~json
{"request_id":"<UUID>","question":"最近30天销售额","session_id":"<可选已有会话UUID>"}
~~~
新增GET /api/analysis-requests/{request_id}，不启动模型、SQL生成或分析查询。

POST200：success/failed/interrupted等持久化终态；202：重复POST观察到processing。
参数422、内容冲突409、未知请求404，数据库或配置缺失安全返回503。
持久化任务失败以200加status=failed/error返回，前端显式判断，不以HTTP200认定成功。

结果包含analysis_id、request_id、question、generated_sql、columns、rows、row_count、
execution_time_ms、status、error；兼容query_result、summary、metrics、chart_config和created_at。
失败不填示例结果；旧历史报告允许request_id为空，详情不重跑SQL。
新增result_sets扩展槽，本阶段最多一个QueryResult。第三阶段可扩展带result_id、SQL、
指标和图表的多结果对象，并保持平铺字段映射主结果；本轮无多查询Agent或复杂工作流。

## 4. 实际测试证据

新增及受影响后端用例共121个，分批执行；各轮定向回归有重叠，不得将轮次简单相加：
- SQLGlot：48 PASS。
- Qwen Mock：15 PASS。
- 查询器/权限/字段/模式/结果边界：21 PASS。
- 幂等/并发/中断/事务回滚/API到历史：14 PASS。
- API参数及契约：21 PASS。
- 离线网络边界：2 PASS。
测试阻断应用网络，只允许Windows asyncio内部socketpair。
SQLite仅新建pytest专用临时数据库，不代表真实MySQL事务、角色或权限验收。

实际批次：
1. 初版SQL/Qwen/查询：80 PASS。
2. 幂等：13 PASS；API当轮被测试夹具误拦Windows socketpair，尚未执行成功。
3. 修正测试隔离后仅API+网络边界：23 PASS。
4. 新增API到历史集成：1 PASS。
5. 字段/SQL模式收紧后仅SQL/查询回归：68 PASS。
6. 冒号字面量执行修复后仅查询回归：21 PASS。
旧的无变化数据库初始化和种子测试不重复执行，复用阶段1证据。

前端新增单元测试4 PASS：唯一ID、GET恢复、共享已发请求、失败不重发。
TypeScript+Vite构建PASS，未部署构建产物。
独立5174浏览器Mock共3个唯一场景PASS（2+1分批）：主动提交一次、刷新GET、
旧question路由不提交、处理中/中断状态恢复，全部根/api由合成fixture拦截，未启动后端。
初版URL过宽误拦Vite的/src/api模块；定位后只拦根/api。
处理中按钮文字变化引起测试定位失败，修正为输入框及submit按钮禁用断言后通过。
未跳过断言或放宽业务保护。已通过的前两个浏览器场景未重复执行。

Alembic upgrade 0002 --sql：PASS，仅离线生成SQL，0002只新增表、无旧表ALTER/DROP。
pip check：PASS。Git diff --check：PASS。
前端源码和构建产物未发现后端Key变量或虚构测试Key；实际Key未读取/打印。
临时Vite及浏览器已由测试结束清理，既有服务未重启。

非阻断提示：既有Starlette TestClient/httpx弃用提示及ECharts分包超过500kB。
首次pytest相对cache_dir触发Windows路径检查，改项目内绝对路径后执行，不改系统配置。
当前用例清单及执行记录摘要另存.cache/stage2-verification.json；浏览器JSON在.cache/stage2-browser.json。

## 5. 真实环境边界与运行前条件

真实MySQL连接、0002在线迁移、真实角色授权核验、服务端超时及MySQL并发：NOT_VERIFIED。
真实Qwen认证、网络可达性、实际结构化输出及费用：NOT_VERIFIED。
真实问题到MySQL结果端到端：NOT_VERIFIED。
Docker构建/部署和已有服务更新：NOT_RUN。
不能将Mock PASS写为真实PASS，依赖安装不代表运行服务已更新。

实际运行前独立确认本项目analyst_app目标、备份、迁移授权；权限预检失败不自动改权。
迁移及授权候选说明见stage-2-migration.md，现有两表不改变，旧数据不删除。
后续付费联调须独立授权并明确请求次数/费用；单请求最多一次Qwen，不自动重试。

## 6. 当前进度及第三阶段

第二阶段核心开发及离线验收完成，V1.0仍缺真实环境最终验收。
第三阶段待开发Pandas数据分析、可信图表选择、LangGraph单Agent、阶段反馈和多结果复合问题。
历史页仍只在默认最近30条内本地搜索，完整服务端搜索/分页另行安排，不属本阶段扩展。
本轮停止，不自动迁移、启动真实环境、调用付费模型或提交Git。

## 7. 参考依据

- [SQLGlot qualification](https://github.com/tobymao/sqlglot/blob/main/sqlglot/optimizer/qualify.py)
- [MySQL 8.0 roles](https://dev.mysql.com/doc/refman/8.0/en/roles.html)
- 固定28.10.1的实际解析及离线测试；未用文档替代实际运行证据。

## 8. 修改文件清单
- README.md
- backend/.env.example
- backend/alembic/versions/0002_analysis_requests.py
- backend/app/api/routes.py
- backend/app/core/config.py
- backend/app/main.py
- backend/app/models/records.py
- backend/app/schemas/api.py
- backend/app/services/analysis.py
- backend/app/services/database.py
- backend/app/services/query.py
- backend/app/services/qwen.py
- backend/app/services/sql_safety.py
- backend/requirements-dev.lock.txt
- backend/requirements.txt
- backend/tests/conftest.py
- backend/tests/test_analysis.py
- backend/tests/test_api.py
- backend/tests/test_network_boundary.py
- backend/tests/test_query.py
- backend/tests/test_qwen.py
- backend/tests/test_sql_safety.py
- docker-compose.yml
- docs/stage-2-migration.md
- docs/stage-2-report.md
- frontend/e2e-stage2/idempotency.spec.ts
- frontend/e2e/workspace.spec.ts
- frontend/nginx.conf
- frontend/package-lock.json
- frontend/package.json
- frontend/playwright.stage2.config.ts
- frontend/src/App.vue
- frontend/src/api/index.ts
- frontend/src/services/analysis.test.ts
- frontend/src/services/analysis.ts
- frontend/src/types/index.ts
- frontend/src/views/AnalysisView.vue
- frontend/src/views/HomeView.vue

# 第三阶段 LangGraph Agent 与智能数据分析报告

> 历史记录：本页的 REAL_MYSQL/REAL_QWEN/E2E 未验证属于当时的离线阶段状态。后续 R5/R6 真实验收见[验收总结](testing-acceptance.md)，当前工作流设计见[专题](agent-workflow.md)；下文记录不改写。

日期：2026-11-21（Asia/Hong_Kong）。源码版本V0.3，基线Commit a043399577e221ba420c7b454739b43c23391f5d。
状态：CODE_COMPLETE / OFFLINE_PASS / REAL_MYSQL_NOT_VERIFIED / REAL_QWEN_NOT_VERIFIED / E2E_NOT_VERIFIED。
本轮不提交Git，不执行真实Qwen/MySQL调用，不应用迁移，不修改账户权限或重启既有服务。

## 1. 实现范围

复用原持久化幂等请求预留，将单 StateGraph 放在唯一执行者内部：
规划 → 授权Schema → Qwen SQL → SQLGlot → 专用只读查询 → Pandas → 可信图表 → 确定性摘要。
最多两个查询。非递归、有界分支，不自动修复SQL，没有多Agent、MCP或工作流编辑器。
未配置checkpointer或远程LangGraph服务；LangSmith tracing_context(enabled=False)禁用本次执行的远程追踪，
无需修改全局环境。测试包括外部追踪环境开关为true的情况。

规划器是可审查的规则规划，不额外调用模型。支持趋势、排名、分类占比最多两项，
排名TopN为1至5；超过支持范围明确拒绝，不默默截断第三项。未识别的自然语言保持单查询，
不承诺通用语义规划。组合问题保留原对象、时间和过滤上下文到每个SQL任务。

## 2. StateGraph状态及节点契约

AgentState包含request_id、question、schema_context、analysis_plan、query_results、metrics、
chart_specs、summary、current_step、error，以及执行索引、区块、工具计数和实际节点轨迹。

| 节点 | 输入 | 输出 |
|---|---|---|
| plan | question | 已验证AnalysisTask列表，最多2个 |
| schema | request_id、Settings | 通过既有权限工具取得的授权Schema |
| generate_sql | 单个任务、Schema | 现有SQLProposal中的候选SQL |
| validate_sql | 候选SQL、Schema | 原AST模块生成的安全SQL |
| execute_query | 安全SQL | 原执行器再次核验后的真实QueryResult及耗时 |
| analyze_data | 受限结果、任务意图 | 类型、精确金额统计、趋势/排名、空值和摘要 |
| build_chart | 分析数据 | ChartSpec或表格回退、AnalysisSection |
| summarize | 已完成区块、错误 | success/partial/failed、确定性摘要 |

正常单查询8个节点、双查询13个节点，工作流轨迹上限16，SDK recursion_limit为18（含调度/终态余量）。
保留终态处理槽；超限不增加工具调用，SDK硬上限异常只保留已完成状态并返回失败/不完整，
不恢复或重复已执行节点。测试覆盖应用上限及SDK GraphRecursionError回退。

工具上限：授权Schema工具1次，Qwen生成最多2次，业务查询最多2次。
只读执行器内部仍会检查权限/实际Schema及AST；这些元数据读取和幂等状态读取不冒充业务查询计数。
每个工作节点前复用require_owner，过期或终结的请求不能继续模型/查询步骤。
已完成请求、失败请求、处理中请求的原有持久化唯一约束及中断恢复语义保留。

## 3. 确定性Pandas分析

仅处理SQL安全执行器已返回的有界QueryResult；先校验行数、列数、行形状和大小，再构造DataFrame。
最大1000行、32列、1000000字符；默认查询层仍限制200行/200000字符，数据分析不能放宽查询层。
不执行模型Python/JavaScript、df.eval或任意表达式。

- 识别时间、数值、标识符、分类和空列。名称/编码不因看起来像数字而被默认求和。
- 数值按Decimal处理，业务金额统计避免二进制浮点累加；局部精度38，均值不宣称无限精度。
- 提供count/null_count/sum/min/max/mean及范围明确的展示指标。
- 趋势只排序实际时间点，不补不存在日期、不给缺失点补零；重复/缺失时间不会生成误导性趋势差值。
- 对已返回数据排序取TopN，明确标注返回数据范围，不自行宣称全库排名。
- 分类聚合结果的合计/最高分类占比由实际值计算；无有效分母或缺失时不虚构占比。
- 空结果明确提示，不把没有记录解释成业务值为零。
- 汇总仅从数据及已完成区块生成，不调用模型编写业务数字或结论。

## 4. 可信图表与前端兼容

图表仅允许line/bar/pie/donut；Pydantic禁止未知选项、非法类型、重复系列和缺失字段。
ChartBinding验证真实字段、数值、标签及占比约束。不可绘图时保留数据表格和原因。
负值/缺失/全零占比、重复标签、超过200点、分类过多、过大或不适合浮点展示的高精度数值均不强行作图。
前端只从既有白名单字段构建ECharts选项，不透传可执行配置。

金额表格保留字符串；图表按严格数字语法转换。缺失/非有限值改为null而不是0。
相应旧断言仍检查200行限制和非法值安全，并加强为null空缺；没有删除断言或降低安全规则。

原四页布局保留，仅新增AnalysisSectionView复用指标卡、ChartView、ElTable、SqlDrawer。
支持区块SQL和数据、明确部分失败提示，历史卡片可标记不完整。
旧单结果/示例没有analysis_sections时继续使用原显示分支。
刷新/请求恢复仍仅GET，不创建新request_id或发起模型调用。

## 5. API与历史快照

POST /api/analyze和GET /api/analysis-requests/{request_id}保持路径及幂等语义。
同一request_id最多一次逻辑Agent任务，两条查询共用该请求，不拆为两个独立计费任务。

新增字段：
- analysis_sections：最多2个区块，含id/title/generated_sql/columns/rows/row_count/source_row_count、
  metrics/chart_spec/execution_time_ms/status/summary/warnings/column_types/statistics/error。
- is_complete、planned_queries、completed_queries、agent_steps、tool_counts、current_step。
- error.stage：明确失败节点。

原generated_sql、columns、rows、query_result、metrics、chart_config映射首个成功区块；
顶层execution_time_ms仍为首个成功查询耗时，避免旧SQL抽屉误显示两条查询的合计；新增total_execution_time_ms保存已完成查询耗时合计。失败未取得的耗时不当作成功测量值。
result_sets由最多1个扩展到最多2个，旧缓存可继续解析。

第二个查询失败：status=partial、is_complete=false，保留第一个区块，失败区块有阶段及安全错误。
第一项失败：停止后续工具调用；不拿未完成数据伪装成功。
旧失败缓存没有新增完整性字段时也会归一为is_complete=false。

analysis_requests.response与analysis_records.analysis_result原有JSON字段保存完整报告；
partial也保存历史，并保留execution_status=partial。缓存与历史仍在同一事务提交。
原平铺历史记录仍走兼容读取，查看历史不会重新执行SQL。
没有新增迁移，没有修改ORM/0002；0002仍未在线应用。

## 6. 实际离线测试

本轮直接执行98个新增及受影响后端唯一用例，分批去重：
- Pandas分析：18 PASS。
- 图表Schema/回退：20 PASS。
- LangGraph状态/顺序/预算/失败：17 PASS。
- 持久化幂等/单双查询并发/中断/API历史：18 PASS。
- API及旧缓存兼容：25 PASS。
第二阶段未变化的SQLGlot48、Qwen Mock15、执行器21及网络边界证据复用，不重复运行。

实际批次与修复：
1. 原幂等/API受影响回归35 PASS。
2. 新分析/图表/图首次47 PASS、步骤上限1 FAIL。
3. 修正上限异常终态后工作流13 PASS。
4. 双查询缓存、partial历史和大图回退新增3 PASS。
5. 分类识别/精度/TopN直接变更后分析+图表+工作流54 PASS。
6. 原幂等及新增多结果并发/API回归18 PASS。
7. SDK硬上限新增回退1 PASS。
8. 旧缓存完整性新增4 PASS。
9. 兼容耗时映射修正后定向双查询缓存1 PASS；新增字段仅类型检查，不重复完整前端构建。
各轮存在重叠，不能把轮次数量简单相加。所有应用网络连接由测试夹具阻断，
只有Windows asyncio内部socketpair例外；数据库仅为pytest专用临时SQLite。

前端图表单元9 PASS（含Decimal字符串、null、未知字段、代码不透传和200行上限）。
初版转换转义错误由新用例发现并修正后回归通过，没有放宽断言。
TypeScript+Vite构建PASS；沿用既有ECharts超过500kB体积提示，未提高阈值掩盖。

离线浏览器6个唯一场景PASS：原3个主动提交/刷新GET/中断恢复，加双结果图表及区块SQL、
partial保留成功区块、空结果表格回退。所有根/api请求Mock，不启动后端。
首轮5 PASS，双结果标题定位有h2/h3歧义1 FAIL；仅按标题层级修正后单项回归1 PASS。
其他5个已通过场景未重复执行。第二阶段报告文件未覆盖。
第三阶段临时测试服务由Playwright退出，不保留常驻进程。

依赖检查pip check PASS。阶段2的Qwen/SQLGlot/只读执行器/ORM/迁移0002字节与基线一致。
没有运行真实MySQL、Qwen、Alembic迁移、Docker或Git写入。

## 7. 真实验收、主要阻塞与下一阶段

源码完成与离线PASS不代表真实环境PASS：
REAL_MYSQL_NOT_VERIFIED：真实连接、0002在线迁移、真实权限/角色、超时与事务仍未验收。
REAL_QWEN_NOT_VERIFIED：真实认证、网络、SQL语义与费用仍未验收。
E2E_NOT_VERIFIED：浏览器到真实Qwen/MySQL完整问数未执行。
运行服务版本及部署未核验，本轮未执行部署或重启。

主要剩余依赖是独立真实资源/调用授权与已有0002迁移的目标确认。
建议第四阶段：确认专用MySQL及备份/迁移授权，验证只读权限；批准有限模型预算后进行单/双查询真实验收，
核验时间范围及Top5业务口径、历史恢复和部分失败。需要实时进度反馈、历史分页等增强时再明确范围。
本轮只有终态节点轨迹，没有冒称实现实时SSE或通用多查询Agent。

下一阶段和任何Git提交/部署/付费调用均需新的明确任务授权，本轮完成后停止。

## 8. 参考与证据

- [LangGraph StateGraph](https://github.com/langchain-ai/docs/blob/main/src/oss/langgraph/graph-api.mdx)
- [LangSmith tracing context](https://reference.langchain.com/python/langsmith/run_helpers/tracing_context)
- [LangGraph recursion limit](https://langchain-ai.github.io/langgraph/troubleshooting/errors/GRAPH_RECURSION_LIMIT/)
- 本地.cache/stage3-verification.json记录源文件指纹和分批证据摘要。
- .cache/stage3-browser.json为最后定向浏览器运行的原始JSON，不冒充完整6项同轮结果。
- 第三阶段源码没有真实数据、Key或Token；配置仍由既有后端机制加载。

## 9. 修改文件清单
- README.md
- backend/app/agent/__init__.py
- backend/app/agent/workflow.py
- backend/app/api/routes.py
- backend/app/main.py
- backend/app/schemas/api.py
- backend/app/services/analysis.py
- backend/app/services/charts.py
- backend/app/services/data_analysis.py
- backend/requirements-dev.lock.txt
- backend/requirements.txt
- backend/tests/test_agent_workflow.py
- backend/tests/test_analysis.py
- backend/tests/test_api.py
- backend/tests/test_charts.py
- backend/tests/test_data_analysis.py
- docs/stage-3-report.md
- frontend/e2e-stage2/stage3-reports.spec.ts
- frontend/e2e/workspace.spec.ts
- frontend/package-lock.json
- frontend/package.json
- frontend/playwright.stage3.config.ts
- frontend/src/App.vue
- frontend/src/components/AnalysisSectionView.vue
- frontend/src/components/ReportCard.vue
- frontend/src/types/index.ts
- frontend/src/utils/chart.test.ts
- frontend/src/utils/chart.ts
- frontend/src/views/AnalysisView.vue
- frontend/src/views/HomeView.vue

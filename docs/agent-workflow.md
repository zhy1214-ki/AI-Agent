# LangGraph Agent 工作流设计

[文档导航](README.md) · [API 与恢复时序](api.md) · [R5 实际轨迹](acceptance/R5/agent-workflow.md)

## 有界单图

[workflow.py](../backend/app/agent/workflow.py) 使用一个 StateGraph，没有多 Agent、LLM 规划器或外部 checkpoint。AnalysisService 先预留 request_id 的唯一执行权，再运行此图；最终在图外完成持久化。

```mermaid
flowchart TD
  Start["START"] --> Plan["plan"]
  Plan -->|成功| Schema["schema"]
  Schema -->|成功| Generate["generate_sql"]
  Generate -->|成功| Validate["validate_sql"]
  Validate -->|成功| Execute["execute_query"]
  Execute -->|成功| Analyze["analyze_data"]
  Analyze -->|成功| Chart["build_chart"]
  Chart --> More{"还有计划区块且无错误？"}
  More -->|是| Generate
  More -->|否| Summarize["summarize"]
  Plan -->|失败| Summarize
  Schema -->|失败| Summarize
  Generate -->|失败| Summarize
  Validate -->|失败| Summarize
  Execute -->|失败| Summarize
  Analyze -->|失败| Summarize
  Chart -->|失败| Summarize
  Summarize --> End["END"]
```

规划按关键词选择 trend、ranking、distribution，至多两项，排序固定为趋势、排名、占比。TopN 仅 1—5；超过两项或超出 Top5 会拒绝，不静默截断。未识别意图为单个 general 任务。多区块问题保留原对象、日期和过滤上下文，并追加该区块要求。

## 状态与节点契约

| 节点 | 主要输入与输出 |
| --- | --- |
| plan | question → AnalysisTask 列表，包含 id、title、purpose、chart_hint、top_n |
| schema | reader 权限预检 → 授权 SchemaResponse |
| generate_sql | 当前任务问题与授权 Schema → SQLProposal.sql；answerable=false 则结束 |
| validate_sql | 候选 SQL → SQLGlot 重新生成的 safe_sql |
| execute_query | 执行器重新核验权限、Schema 和 AST → QueryResult、实际 SQL、耗时 |
| analyze_data | 有界结果 → 类型、Decimal 统计、展示结果、warnings、确定性摘要 |
| build_chart | 分析结果与 hint → 可信 ChartSpec 或表格回退，追加成功区块并推进索引 |
| summarize | 汇总已有成功区块、错误与完整性，不调用模型 |

AgentState 还保存 request_id、query_index、analysis_sections、query_results、metrics、chart_specs、current_step、error、agent_steps、tool_counts 等。每次 generate_sql 前清理上一候选 SQL 和当前结果，避免失败区块引用上一块数据。

## 资源与失败行为

- MAX_QUERIES=2，模型/业务查询计数分别不超过 2；schema 节点计数不超过 1。执行器仍会在每条查询连接上重新读取结构，不能据此宣称总元数据 SQL 只有一次。
- MAX_STEPS=16；LangGraph recursion_limit 为 18，预留终止汇总空间。GraphRecursionError 保留完成区块，不重跑节点。
- 除 summarize 外，节点开始前通过 require_owner 核对请求仍为 processing；租约为固定期限，不是心跳续租。
- 每区块一次 Qwen，无模型自修复、自动重试或额外摘要请求。默认 25 秒、1200 输出 Token；允许配置范围见[部署参数](windows-setup.md)。
- 发生节点错误后直接汇总。已有成功区块时为 partial，否则 failed；错误带 stage。plan/schema 失败可能没有区块，后续节点失败追加当前 failed 区块。
- LangSmith 导出在本次图执行上下文中禁用，不依赖修改全局环境。依赖中存在 SDK/checkpoint 包不代表实现了远程服务或工作流恢复。

## 报告与持久化

analysis_sections 最多两项，各自包含 SQL、列/行、统计、指标、图表、warnings 及状态。旧平铺字段映射第一个成功区块；result_sets 只含成功区块。顶层 is_complete 仅在 success 时为真，前端显式呈现 partial/failed。

AnalysisService 将终态缓存与 success/partial 的历史报告及必要会话放在同一事务提交；failed/interrupted 不产生新的历史报告。条件更新要求仍拥有 processing 且租约未到期，晚到执行者不得覆盖终态。详见[数据库](database-design.md)和[API](api.md)。

真实固定任务的节点轨迹及两阶段观察器结果保留在 [R5 归档](acceptance/R5/README.md)。参考数据核验是验收工具的职责，不是此图中的通用业务语义证明节点。

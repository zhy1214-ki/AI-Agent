# LangGraph 实际运行链路

[阶段导航](README.md) · [完整报告](acceptance-report.md)

R5.6 使用既有 [workflow.py](../../../backend/app/agent/workflow.py) 和 [AnalysisService](../../../backend/app/services/analysis.py)。观察器仅拦截、计数和核验，未替换生产业务实现。

```mermaid
flowchart TD
  Request["一次 POST 与一个 request_id"] --> Reserve["幂等服务预留唯一任务"]
  Reserve --> Plan["plan：趋势与 Top5"]
  Plan --> Schema["schema：授权结构与权限核验"]
  Schema --> Generate["generate_sql：单次 Qwen"]
  Generate --> Validate["validate_sql：原 SQLGlot 安全校验"]
  Validate --> Execute["execute_query：reader 与只读事务"]
  Execute --> Compare["观察器：立即精确对照参考结果"]
  Compare --> Analyze["analyze_data：Pandas 与 Decimal"]
  Analyze --> Chart["build_chart：字段绑定与 ChartSpec"]
  Chart --> More{"还有计划区块？"}
  More -->|是| Generate
  More -->|否| Summary["summarize：确定性汇总"]
  Compare -->|不一致或异常| Stop["阻断后续调用并保留现场"]
  Summary --> Persist["原幂等服务原子保存报告与会话"]
  Persist --> Recover["GET 请求状态与历史详情恢复"]
```

## 实际节点轨迹

R5.6 保存的 `agent_steps` 按顺序为：

```text
plan → schema
→ generate_sql → validate_sql → execute_query → analyze_data → build_chart
→ generate_sql → validate_sql → execute_query → analyze_data → build_chart
→ summarize
```

共 13 个实际节点记录。`tool_counts` 为 schema_calls=1、model_calls=2、query_calls=2。规划和汇总不额外调用模型；图中的参考对照是独立观察器在执行器返回前插入的检查，不是新增 LangGraph 节点。

## 硬边界

- 原实现 MAX_QUERIES=2、MAX_STEPS=16；模型 HTTP 重试为 0。
- 每次模型输出上限 1200 Token、请求超时 25 秒；预算与本任务授权绑定。
- 每次执行器独立核对 reader 身份、逐表权限、当前 schema 与 SQL AST，使用只读事务及结果限制。
- 观察器完成第一区块的真实结果核验后才将其加入已通过集合；未通过时第二次模型请求和业务查询均阻断。
- 完成后的 GET 只恢复已有响应，不重新分析；处理中请求可能有过期归并，因此真实验收只读取本次已成功任务。

## 成功与持久化

两个分析区块共享同一 request_id 和同一报告。analysis_requests 结果缓存、analysis_records 和关联 chat_sessions 由原持久化服务处理；观察器不删除或修复数据库记录。报告包含两个区块的 SQL、真实结果、指标和 ChartSpec。

此轨迹证明该次任务实际走完链路；不表示工作流编辑器、多 Agent、外部 checkpoint 或所有失败分支已获真实验收。

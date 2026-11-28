# API 接口与恢复协议

[文档导航](README.md) · [请求工作流](agent-workflow.md) · [安全机制](sql-safety.md)

依据 [routes.py](../backend/app/api/routes.py)、[api.py](../backend/app/schemas/api.py) 和 [AnalysisService](../backend/app/services/analysis.py)。开发入口为 `http://127.0.0.1:8002/api`；Vite 5174 的 `/api` 代理相同路由。容器网页 8082 经 Nginx 代理 backend:8000，不额外发布后端端口。接口没有身份认证，CORS 只限制浏览器来源。

## 路由清单

| 方法 | 路径 | 输入 | 响应与副作用 |
| --- | --- | --- | --- |
| GET | /health | 无 | status/service/version/stage/ai_enabled；不连接数据库，ai_enabled 只反映凭证配置齐备 |
| GET | /database/status | 无 | DatabaseStatus：connected/not_configured/unavailable、库名、表数、检测时间与消息；有连接探测/元数据读取，无配置保存 |
| GET | /database/schema | 无 | SchemaResponse：授权五表及字段；可能连接失败或配置缺失；无业务统计查询 |
| POST | /analyze | AnalyzeRequest | 首次执行或读取同 ID 缓存；可调用模型、业务 SELECT 并写应用库；processing 返回 202，其余业务响应为 200 |
| GET | /analysis-requests/{request_id} | UUID | AnalysisResponse；不启动模型/业务分析，但过期 processing 可能被更新为 interrupted；即使 processing，GET 默认仍为 200 |
| GET | /history | search 默认空、最长 200；limit 默认 30、范围 1—100 | HistoryResponse.items，按会话标题字面包含匹配、创建时间倒序；无分页游标；仅应用库读取 |
| GET | /history/{analysis_id} | UUID | 保存的 AnalysisResponse 快照；旧记录兼容平铺结构；不重新执行 SQL |

开发环境另有 FastAPI 默认 `/docs`、`/redoc`、`/openapi.json`。Nginx 仅代理 `/api/`，容器网页的 `/docs` 不能据此视为后端文档入口；生产发布配置未在本轮验收。

## 分析请求

以下仅为结构模板，占位符需替换，不能直接作为合法 UUID 请求使用；本轮没有发送请求。

```json
{
  "request_id": "<新的UUID>",
  "question": "分析指定日期范围的每日销售趋势和销售额最高的5个商品，仅统计paid和completed订单",
  "session_id": "<可选的既有会话UUID，不使用时省略该字段>"
}
```

question 去除首尾空白后为 1—2000 字符；request_id 必填 UUID；session_id 可省略/null，首次执行指定时必须存在。额外字段被拒绝。新的 request_id 代表新的逻辑任务，不是失败重试手段。

同一 request_id、问题及 session_id 重复 POST 只恢复已有响应；同 ID 换问题/会话返回 409。处理中响应可能为 202，完成、失败或中断有缓存后不重新分析。当前工作是同步请求链路，不是后台任务队列；网络超时不意味着任务未写入，应先 GET 原 ID。

## 响应契约

| 字段组 | 含义 |
| --- | --- |
| analysis_id / request_id / question / created_at | 报告及请求标识、问题、UTC 时间 |
| status / error / is_complete | success、partial、failed、processing、interrupted 等实现状态；error 可含 code/message/stage；仅 success 完整 |
| analysis_sections | 最多两个区块，含 id/title/status/SQL、columns/rows/row_count、source_row_count、metrics、chart_spec、summary、column_types、statistics、warnings、error |
| generated_sql / metrics / chart_config / query_result | 兼容第一成功区块的平铺字段；无成功区块时为空结果 |
| columns / rows / row_count / result_sets | 顶层兼容数据与成功区块结果集，result_sets 最多两个 |
| planned_queries / completed_queries | 计划与完成区块数；partial 不能当完整报告 |
| current_step / agent_steps / tool_counts | 阶段名、最多 16 条节点轨迹、模型/Schema/业务查询计数，不是供应商 Token usage 或账单 |
| execution_time_ms / total_execution_time_ms | 第一成功区块及成功区块累计查询耗时，不是完整 HTTP 任务总时长 |

QueryResult 为 columns、rows、row_count；金额 Decimal 保持十进制字符串，日期序列化，非有限浮点变 null。ChartSpec 只含 type/title/x_field/y_fields；type 为 line/bar/pie/donut，y_fields 1—4 项且与 x 不重复，字段须存在。模型生成的 JavaScript/ECharts 任意选项不属于 API。

DatabaseStatus 另含 database_type=MySQL、database_name、status、table_count（可空）、checked_at、message。SchemaResponse 含 database_name 与 tables；每表 name/comment/columns，每列 name/data_type/primary_key/nullable/comment。HistoryItem 含 analysis_id、question、title、status、is_complete、summary、chart_config、query_result、created_at，不是完整多区块详情。

## HTTP 错误与业务失败

统一错误外形为 `{"error":{"code":"...","message":"..."}}`，参数验证还可带 fields。常见 HTTP 422 为请求格式错误，404 为未知请求/报告/会话，409 为 ID 冲突，503 为数据库或配置不可用。提供商/查询错误若发生在已预留任务内，通常被记录成 HTTP 200 的 failed/partial 响应及 error.stage，不能把所有模型错误简单标为 HTTP 502/504。

GET 恢复失败或持久化异常仍可能走 HTTP 错误处理。调用者必须同时检查 HTTP 状态及业务 status/is_complete，不显示提供商原始异常、密码或完整连接字符串。

## 分析与恢复时序

```mermaid
sequenceDiagram
  participant UI as Vue前端
  participant API as FastAPI和AnalysisService
  participant APP as analyst_app
  participant G as StateGraph
  participant Q as Qwen
  participant D as reader与analyst_demo
  UI->>API: 显式POST，request_id和问题
  API->>APP: 查询已有请求所有权
  alt 同ID与相同内容已存在
    APP-->>API: 缓存、processing或终态
    API-->>UI: 200缓存或202处理中，不重跑
  else 新任务且前置条件通过
    API->>APP: 插入processing并提交预留事务
    API->>G: 执行有界分析图
    loop 最多两个区块，错误即终止后续区块
      G->>Q: 一次结构化Text-to-SQL，无重试
      Q-->>G: 候选SQL
      G->>D: SQLGlot与权限核验后只读执行
      D-->>G: 受限结果，回滚查询事务
    end
    G-->>API: Pandas、图表与确定性汇总
    API->>APP: 条件更新缓存，success或partial同事务保存历史
    APP-->>API: 提交结果
    API-->>UI: 200终态及报告或业务错误
  end
  opt 刷新、响应丢失或手动恢复
    UI->>API: GET原request_id，不重新POST
    API->>APP: 查询缓存与租约
    opt processing已过期
      API->>APP: 条件更新为interrupted
    end
    API-->>UI: 既有报告或请求状态
  end
  UI->>API: GET历史报告analysis_id
  API->>APP: 读取保存快照
  API-->>UI: 还原报告，不调用Qwen或业务SQL
```

该图不把 GET 状态接口泛化为绝对零写入。只读验收应限定已成功请求，并使用相应运行门禁，不能读取不相关过期 processing 后仍声称零写入。历史详情 GET 本身不做过期归并。

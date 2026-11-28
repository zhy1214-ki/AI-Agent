# SQL 安全机制

[文档导航](README.md) · [Agent](agent-workflow.md) · [已知限制](limitations.md)

## 执行链路

```mermaid
flowchart TD
  Pre["authorized_schema：reader身份与权限预检"] --> Schema["固定授权表与字段"]
  Schema --> Model["Qwen一次结构化候选输出"]
  Model --> Proposal["SQLProposal严格类型与一致性校验"]
  Proposal --> AST["图节点SQLGlot校验与重新生成SQL"]
  AST --> Connection["execute_query：独立reader连接"]
  Connection --> Verify["同连接核验身份、角色、授权及基表"]
  Verify --> Current["重新读取Schema并再次校验AST"]
  Current --> Readonly["会话超时与只读事务设置"]
  Readonly --> Execute["执行重新生成的SQL"]
  Execute --> Bound["行数、重复列和结果字符数检查"]
  Bound --> Serialize["Decimal字符串等安全序列化"]
  Serialize --> Rollback["回滚查询事务并关闭连接"]
  Rollback --> Return["返回受限QueryResult"]
  Proposal -->|不符合| Deny["拒绝，不自动修复或重试"]
  AST -->|不符合| Deny
  Verify -->|无法确认| Deny
  Current -->|不符合| Deny
  Bound -->|超限| Deny
```

拒绝或异常同样释放连接；执行查询的 finally 执行 rollback。生产路径未插入固定参考 SQL 比较节点；R5 观察器的两阶段业务结果核验是独立验收机制。

## 模型与 AST 边界

[qwen.py](../backend/app/services/qwen.py) 要求恰好 answerable:boolean、sql:string、explanation:string；SQL 最长 12000 字符，解释最长 500，额外字段拒绝，answerable 与 SQL 是否非空必须一致。请求禁用自动重试、环境代理和重定向跟随，截断、异常结构或超大响应拒绝，不发第二次“修复”请求。提示词不是安全授权依据。

[sql_safety.py](../backend/app/services/sql_safety.py) 使用 MySQL 方言解析，只有一条根 SELECT，允许受限非递归 CTE/子查询。它逐 AST 节点和作用域检查，并限定物理来源、字段解析、星号展开及数据库限定。最终执行重新生成并补限额的 SQL，不执行模型原始字符串。

拒绝多语句、DML/DDL、跨库、未授权表字段、注释/hint、递归 CTE、会话变量、文件写入、锁、未知节点/函数、无 ON/USING 的 JOIN 和 CROSS JOIN 等未经批准结构。可表达的 SELECT 不等于任意 SQL 功能全集，无法确定的引用或结构失败即拒绝。

固定 AUTHORIZED_COLUMNS 只批准五表的 20 个业务字段；新加物理字段不会自动开放。数据库 introspection 与模型白名单相交，未知 Schema 不可直接扩大授权。

## reader 身份与权限

[query.verify_readonly](../backend/app/services/query.py) 检查：账号必须为 analyst_reader 且不同于 app/admin，当前库 analyst_demo，活动角色 NONE、mandatory_roles 为空，sql_mode 不含 NO_BACKSLASH_ESCAPES；SHOW GRANTS 必须可完整识别为 USAGE 和五表逐表 SELECT，且均为 BASE TABLE。

全局/库级/列级额外授权、角色（含未激活）、写权限、GRANT OPTION、代理/动态权限或无法识别的授权均不能默认通过。SHOW GRANTS 的严格文本语法只用于服务器元数据，不替代模型 SQL 的 AST 解析。失败不回退管理员账户，不自动 GRANT/REVOKE。

Schema/状态页面接口只提供连接与授权结构展示，不能据“连接正常”推断分析执行器的全部权限门禁已通过；Agent 的预检和每次执行器连接会另外核验。

## 执行与资源限制

| 项目 | 默认值 | 源码允许范围或实际含义 |
| --- | --- | --- |
| QUERY_TIMEOUT_MS | 3000 | Settings 允许 100—10000；设置 MySQL SESSION MAX_EXECUTION_TIME，不是所有 HTTP 阶段统一期限 |
| QUERY_MAX_ROWS | 200 | 1—1000；外层 LIMIT 取请求值与上限较小者，fetchmany 上限加一并再次检查 |
| QUERY_MAX_RESULT_CHARS | 200000 | 1000—1000000；按单元格字符串长度累计，不是整个 JSON 字节大小 |
| 查询事务 | READ ONLY | 设置后 commit 配置阶段，再执行查询，finally rollback；不会写业务数据 |
| 返回值 | Decimal 保持字符串 | 日期序列化，非有限浮点变 null，重复列名和不支持类型拒绝 |
| 单任务 | 最多两个模型/业务查询 | 规则规划与工作流独立计数，Schema 元数据不属于业务查询次数 |

Pandas 另限制结果形状（最多 1000 行、32 列等），图表还限制点数、分类数、数值精度及字段绑定，不能据 SQL 行数合规认为一定有图表。完整说明见[工作流](agent-workflow.md)。

## 不能由安全通过推出的结论

SQL 安全检查不证明日期、状态、聚合口径、JOIN 去重和最终排序全部正确。Top5 最外层排序稳定性、复杂 SQL 静态语义、超时/行数上限的真实触发测试等应分别记录；已有配置或离线用例不是已触发过对应实时行为。

应用库 app 账户可写历史；“演示库只读”不代表整个 API 零写入。无认证、默认本机边界、单次演示验收等限制见[已知限制](limitations.md)，本轮不修改任何安全规则。

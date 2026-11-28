# 数据库与账户设计

[文档导航](README.md) · [迁移说明](stage-2-migration.md) · [SQL 安全](sql-safety.md)

## 数据库职责

`analyst_app` 保存请求所有权、终态响应、分析历史及会话；`analyst_demo` 保存五张电商演示表。库名在 Settings 中固定，不是任意数据库连接功能。初始化脚本另外在两个库各建 `_analyst_project` 归属标记，Alembic 在应用库维护 `alembic_version`；这些辅助表不属于模型白名单。

业务表源于 [demo_schema.sql](../database/init/demo_schema.sql)，应用表源于 [0001](../backend/alembic/versions/0001_application_tables.py)、[0002](../backend/alembic/versions/0002_analysis_requests.py)，ORM 见 [records.py](../backend/app/models/records.py)。0001 → 0002 的迁移不会创建演示业务表。

## ER 图

```mermaid
erDiagram
  chat_sessions ||--o{ analysis_records : "session_id FK"
  categories ||--o{ products : "category_id FK"
  customers ||--o{ orders : "customer_id FK"
  orders ||--o{ order_items : "order_id FK"
  products ||--o{ order_items : "product_id FK"
  chat_sessions {
    string id PK
    string title
    datetime created_at
    datetime updated_at
  }
  analysis_records {
    string id PK
    string session_id FK
    text question
    text generated_sql
    json analysis_result
    json chart_config
    json query_result
    string execution_status
    int execution_time_ms
    datetime created_at
  }
  analysis_requests {
    string request_id PK
    string analysis_id UK
    text question
    string session_id
    string status
    json response
    datetime lease_until
    datetime created_at
  }
  categories {
    int id PK
    string name
  }
  customers {
    int id PK
    string name
    datetime created_at
  }
  products {
    int id PK
    string name
    int category_id FK
    decimal price
    datetime created_at
  }
  orders {
    int id PK
    int customer_id FK
    decimal total_amount
    string status
    datetime created_at
  }
  order_items {
    int id PK
    int order_id FK
    int product_id FK
    int quantity
    decimal unit_price
  }
```

图中仅绘制真实外键。`analysis_requests.analysis_id` 是唯一列，和历史报告 ID 有逻辑关联但没有外键；其可空 session_id 也没有外键。请求失败时可以没有 analysis_records；未指定会话时，完成服务为报告生成会话，但不会把解析后的新会话 ID 回填到请求的 session_id。因此不能画成三张应用表之间的强制一对一外键关系。

## 应用表约束

| 表 | 字段与约束要点 |
| --- | --- |
| chat_sessions | id VARCHAR(36) 主键；title VARCHAR(200)；created_at/updated_at DATETIME；均非空 |
| analysis_records | id VARCHAR(36) 主键；session_id 非空外键；question/generated_sql TEXT；analysis_result/query_result 非空 JSON；chart_config 可空 JSON；execution_status VARCHAR(24)；execution_time_ms INT；created_at DATETIME |
| analysis_requests | request_id VARCHAR(36) 主键；analysis_id VARCHAR(36) 非空唯一；question TEXT；session_id VARCHAR(36) 可空；status VARCHAR(24)；response JSON 可空；lease_until/created_at DATETIME |

0001 为 analysis_records.session_id、created_at 建索引；0002 仅新增请求表及 analysis_id 唯一约束。状态是应用约定，不是数据库 ENUM/CHECK。时间由应用生成 UTC 后以无时区 DATETIME 保存，响应再附 UTC 时区；不要把它当作数据库自动生成的时间戳。

请求先在独立事务预留，主键争抢决定唯一执行者。完成时条件更新请求终态，并在 success/partial 时同事务插入报告及必要会话；没有历史的成功缓存不应单独提交。缓存 JSON 保存完整多区块响应，平铺历史字段兼容第一成功区块。

## 演示表及口径

| 表 | 字段 |
| --- | --- |
| categories | id INT 主键；name VARCHAR(80) 非空 |
| customers | id INT 主键；name VARCHAR(100)、created_at DATETIME 非空 |
| products | id 主键；name VARCHAR(120)；category_id 外键；price DECIMAL(12,2)；created_at；均非空 |
| orders | id 主键；customer_id 外键；total_amount DECIMAL(12,2)；status VARCHAR(20)；created_at；均非空；created_at 有索引 |
| order_items | id 主键；order_id、product_id 外键；quantity INT；unit_price DECIMAL(12,2)；均非空 |

MySQL INT 的反射描述可显示为 INTEGER；字符串列继承数据库 `utf8mb4_unicode_ci`。这些类型描述差异已在 R6 验收中分别核对基础类型与排序规则。

金额使用人民币元。有效订单为 paid/completed，另有 cancelled/pending；状态取值、非负金额及订单头/明细金额一致性由种子生成与验收保证，DDL 没有相应 CHECK 或触发器。真实新数据不能凭外键推定金额口径一致。

种子脚本以本机执行日为基准生成含当天的 90 天明确模拟数据；事务内先确认五表全空，任意非空即跳过，不删除、覆盖或追加。R3 已保存快照共 2610 行，历史固定日期统计不会随系统日期自动更新。

## 账户隔离

| 角色 | 账号 | 初始化授权与用途 |
| --- | --- | --- |
| admin | root 默认值 | 仅独立初始化；创建库、标记、表、账户及 GRANT，API 不使用 |
| app | analyst_app_user | analyst_app.* 的 SELECT/INSERT/UPDATE/DELETE/CREATE/ALTER/INDEX/REFERENCES；应用记录及向上迁移 |
| demo | analyst_reader | 仅五张业务基表逐表 SELECT；不授权标记表、通配库级或写权限 |
| seed | analyst_seed | analyst_demo.* 的 SELECT/INSERT；仅手工填充脚本 |

四个密码必须不同且只保存在本地配置。原生本机初始化默认账号 Host 为 localhost；独立 Docker 场景显式 `--container-accounts` 使用 `%`，不能把它视为允许公网暴露。宿主机映射仍绑定 loopback。初始化含 DDL/GRANT，不能作为无副作用的连接检查。

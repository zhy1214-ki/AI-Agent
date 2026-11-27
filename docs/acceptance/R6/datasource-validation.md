# 数据源连接与 Schema 真实验收

[阶段导航](README.md) · [完整报告](acceptance-report.md)

## 连接与权限

R6-G 通过实际前端数据源页面及原后端接口读取本项目专用 MySQL：`127.0.0.1:3307/analyst_demo`。连接审计确认 `CURRENT_USER()` 为 `analyst_reader@%`，事务只读标记为 1；既有 `query.verify_readonly` 验证逐表 SELECT 白名单，未修改 GRANT 或账户。

`GET /api/database/status` 实际返回 connected、数据库 analyst_demo、可查询表数 5，页面显示“连接正常”。`GET /api/database/schema` 返回真实授权结构，页面的示例结构开关关闭。页面不展示连接密码；账号身份来自后端会话审计，不是由页面的“预配置只读账户”标签推断。

连接探测使用 SELECT 1 和表清单；Schema 使用必要的表定义元数据，不扫描业务行，不运行销售统计，也不保存数据源连接记录。首次 R6 因仅允许读取报告而没有做这项真实数据源检查；R6-G 获独立授权后补齐，不能将首次 UI 展示直接视为当时已连接通过。

## 五张表与 20 个字段

每张表都在真实页面打开结构抽屉，核对字段名、类型和行数；基础类型对照现有初始化 DDL。

| 表 | 字段与基础类型 | 字段数 |
| --- | --- | --- |
| categories | id INT；name VARCHAR(80) | 2 |
| customers | id INT；name VARCHAR(100)；created_at DATETIME | 3 |
| products | id INT；name VARCHAR(120)；category_id INT；price DECIMAL(12,2)；created_at DATETIME | 5 |
| orders | id INT；customer_id INT；total_amount DECIMAL(12,2)；status VARCHAR(20)；created_at DATETIME | 5 |
| order_items | id INT；order_id INT；product_id INT；quantity INT；unit_price DECIMAL(12,2) | 5 |

实际 SQLAlchemy 描述将 INT 展示为 INTEGER，字符串类型附带 `COLLATE "utf8mb4_unicode_ci"`。验收分别核对基础类型及排序规则；排序规则与现有 bootstrap 的数据库定义一致。未为通过检查而修改接口类型、表结构或持久化配置。

## 加载、异常与恢复

真实 Schema GET 延迟期间，检测按钮及页面显示“检测中”。在浏览器内主动中断后续 Schema GET 时，错误提示可见；重新检测恢复五表。该故障仅存在于验收浏览器请求拦截，不停止后端或 MySQL，也不修改数据。

验收工具第一次异常检查存在时序竞争：等待已有表卡片不足以确认前一 GET 完成。原网络记录保留，最终工具等待初次检测完成后仅补验该条件，异常提示和恢复通过。两条预期控制台资源错误来自故障注入，非预期浏览器错误为 0。

R6-G 门禁记录的 81 次元数据读取含只读会话身份探测，不包含驱动/方言初始化查询；另外有 6 次应用报告读取。真实业务统计 SELECT 和数据库写入均为 0。这些属于历史验收计数，本次 Markdown/Git 归档的数据库读取与写入均为 0。

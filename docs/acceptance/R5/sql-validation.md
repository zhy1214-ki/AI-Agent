# SQL 安全校验与真实业务查询

[阶段导航](README.md) · [完整业务对照](business-results.md) · [观察器策略](observer-fixes.md)

## 四层职责

| 层级 | 职责 | 本次结果 |
| --- | --- | --- |
| 项目原始安全层 | SQLGlot MySQL AST、表/字段白名单、只读 SELECT 与结果限制 | 两条实际查询均通过 |
| 数据库执行器 | 同一专用连接核验 analyst_reader 权限、只读事务与超时 | 两次均通过，结束 rollback |
| 独立观察器 | 元数据分类、请求/业务查询计数、静态语义与授权分离 | 元数据不计业务 SELECT；两区块均受控执行 |
| 结果验收 | Decimal 逐日期/商品/金额/顺序对照 R3-C | 两区块完全一致 |

项目安全实现为 [sql_safety.py](../../../backend/app/services/sql_safety.py) 和 [query.py](../../../backend/app/services/query.py)，本次归档不修改它们。

目标为专用演示 MySQL，宿主机仅使用回环地址端口 3307，查询库 analyst_demo，账号 analyst_reader。已验证逐表 SELECT 白名单，没有使用管理员或 seed 账号代替 reader 查询。每次连接的只读状态为 1，autocommit=0，超时 3000ms，上限 200 行与 200000 字符。身份、授权及 schema 读取属于元数据操作，不计入两次业务统计 SELECT。

## 实际执行 SQL 1：每日趋势

下列内容来自 R5.6 已执行 SQL，仅为阅读调整换行，不重新生成或执行。

```sql
SELECT
  DATE(`orders`.`created_at`) AS `sale_date`,
  SUM(`order_items`.`quantity` * `order_items`.`unit_price`) AS `daily_sales_amount`
FROM `analyst_demo`.`orders` AS `orders`
INNER JOIN `analyst_demo`.`order_items` AS `order_items`
  ON `orders`.`id` = `order_items`.`order_id`
WHERE
  `orders`.`status` IN ('paid', 'completed')
  AND DATE(`orders`.`created_at`) >= '2026-10-24'
  AND DATE(`orders`.`created_at`) <= '2026-11-22'
GROUP BY
  DATE(`orders`.`created_at`)
ORDER BY
  `sale_date`
LIMIT 200;
```

本次累计明细金额，按所属订单日期分组；筛选 paid/completed 和 DATE(created_at) 的闭区间。R5.4 基于 R3-C 快照证明逐订单头/明细金额一致，R5.6 实际返回的 30 天金额又逐日匹配参考。没有把订单头金额随每条明细重复相加。

## 实际执行 SQL 2：商品 Top5

```sql
WITH `daily_sales` AS (
  SELECT
    DATE(`orders`.`created_at`) AS `sale_date`,
    SUM(`order_items`.`quantity` * `order_items`.`unit_price`) AS `daily_amount`
  FROM `analyst_demo`.`orders` AS `orders`
  INNER JOIN `analyst_demo`.`order_items` AS `order_items`
    ON `orders`.`id` = `order_items`.`order_id`
  WHERE
    `orders`.`status` IN ('paid', 'completed')
    AND `orders`.`created_at` >= '2026-10-24'
    AND `orders`.`created_at` < '2026-11-23'
  GROUP BY
    DATE(`orders`.`created_at`)
), `top_products` AS (
  SELECT
    `products`.`id` AS `product_id`,
    `products`.`name` AS `product_name`,
    SUM(`order_items`.`quantity` * `order_items`.`unit_price`) AS `sales_amount`
  FROM `analyst_demo`.`orders` AS `orders`
  INNER JOIN `analyst_demo`.`order_items` AS `order_items`
    ON `orders`.`id` = `order_items`.`order_id`
  INNER JOIN `analyst_demo`.`products` AS `products`
    ON `order_items`.`product_id` = `products`.`id`
  WHERE
    `orders`.`status` IN ('paid', 'completed')
    AND `orders`.`created_at` >= '2026-10-24'
    AND `orders`.`created_at` < '2026-11-23'
  GROUP BY
    `products`.`id`,
    `products`.`name`
  ORDER BY
    `sales_amount` DESC,
    `product_id` ASC
  LIMIT 5
)
SELECT
  `top_products`.`product_id` AS `product_id`,
  `top_products`.`product_name` AS `product_name`,
  `top_products`.`sales_amount` AS `sales_amount`
FROM `top_products` AS `top_products`
LIMIT 200;
```

保留模型原始结构：其中 daily_sales CTE 未被最终 SELECT 引用；不能把它省略后称为实际执行原文。top_products 在内部按 sales_amount DESC、product_id ASC 排序并 LIMIT 5，最终查询仍由安全层补充 LIMIT 200。

**最外层 SELECT 没有 ORDER BY。** 本次返回的 ID、名称、金额和顺序都匹配参考，但内部排序不能作为跨次最终输出顺序的保证。本归档未补 ORDER BY、未重发查询、未修改提示词。

## 静态语义与真实结果

两个区块均保留 `SEMANTIC_NOT_VERIFIED`。这与 SQL 安全通过是不同维度，也没有因受控执行而转换为静态业务 PASS。具体原因见[观察器修复](observer-fixes.md)。

固定原始时间条件与参考半开区间 `[2026-10-24 00:00:00, 2026-11-23 00:00:00)` 对应相同日期；本数据模型使用 DATETIME，查询没有做系统/数据库时区修改。结果依据真实数据库行，不是 mock。恶意 SQL 的离线安全测试记录继续复用；R5.6 没有向数据库发送危险 SQL。

本轮文档检查只解析归档 SQL 以确认与证据一致，不访问数据库。查询成功不自动等于业务正确；本次 PASS 依赖执行后的完整参考对照。

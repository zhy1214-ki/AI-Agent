# 第二阶段迁移及影响范围

本轮只交付迁移文件0002，不对任何现有MySQL执行DDL或DML。

新增analysis_requests表：request_id主键，analysis_id唯一，question、可选session_id、
status、response JSON、lease_until及created_at。0001的两张表结构不变，旧数据不回填不删除。
持久化主键负责跨线程/进程请求争抢；失败请求不能自动复用同一ID重跑。
处理中请求在绝对租约到期后由状态读取转为interrupted；不会自动重发模型或查询。
数据库提交结果不确定时先GET原request_id，不以新ID自动重试。

应用版本需在0002成功后启用。未迁移时统一拒绝并提示数据库不可用，不自动建表。
执行在线迁移需要另行确认目标为本项目analyst_app、备份和授权。
候选命令：python -m alembic -c backend/alembic.ini upgrade 0002。
本轮只运行离线upgrade --sql和专用临时SQLite测试，不代表MySQL在线迁移通过。
降级0002会删除幂等记录，属于破坏性操作，禁止自动执行。

SQL查询使用已有analyst_reader连接。运行时核验CURRENT_USER、DATABASE、CURRENT_ROLE、
mandatory_roles、SHOW GRANTS全量授权及基表类型。第二阶段从严拒绝任何角色（含未激活角色）、
全局/数据库通配查询授权、写权限及其他无法识别授权。无法核验即拒绝模型查询。
不会自动创建账号、撤销权限或回退管理员连接。

若现有账号不符合要求，后续独立审核可采用新专用账号，仅对五张授权基表授予SELECT。
示例授权结构：GRANT SELECT ON analyst_demo.orders TO 'analyst_reader'@'localhost'；
其他四表同理。实际账号已存在时不能仅凭该语句证明没有额外权限，必须审核SHOW GRANTS、
角色和mandatory_roles；任何真实创建或修改授权均需用户独立授权，本轮未执行。

权限预检还核对sql_mode；NO_BACKSLASH_ESCAPES可能导致AST生成与服务器字符串解释不同，默认拒绝，不调整全局配置。
字段白名单固定为demo_schema.sql批准字段，后续新增物理字段不会自动授权。
完整候选表授权（仅供独立审批，不自动执行）：
~~~sql
GRANT SELECT ON analyst_demo.categories TO 'analyst_reader'@'localhost';
GRANT SELECT ON analyst_demo.customers TO 'analyst_reader'@'localhost';
GRANT SELECT ON analyst_demo.products TO 'analyst_reader'@'localhost';
GRANT SELECT ON analyst_demo.orders TO 'analyst_reader'@'localhost';
GRANT SELECT ON analyst_demo.order_items TO 'analyst_reader'@'localhost';
~~~
这些语句不能撤销已有宽权限或角色，预检失败时必须先只读核查，不能盲目GRANT绕过门禁。

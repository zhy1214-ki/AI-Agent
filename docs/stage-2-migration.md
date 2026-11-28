# 应用数据库迁移与失败处理

[文档导航](README.md) · [部署指南](windows-setup.md) · [数据库设计](database-design.md)

本文件沿用原“第二阶段迁移”路径，作为当前维护说明。R3-B 已在单独授权、备份验证后把专用实例迁移至 0002；下文供新环境或未来维护人工参考，R7.1 未执行迁移、连接或恢复。

## 迁移链与范围

| Revision | 依赖 | upgrade 操作 |
| --- | --- | --- |
| 0001 | base | chat_sessions、analysis_records；会话外键及两个查询索引 |
| 0002 | 0001 | 新增 analysis_requests；request_id 主键、analysis_id 唯一、状态/租约/缓存字段 |

0002 不改旧表、不回填历史；幂等服务依赖该表。演示五表及归属标记由 bootstrap 创建，不属于迁移。应用启动不自动 create_all 或 upgrade。

[alembic/env.py](../backend/alembic/env.py) 使用 app 账户和 analyst_app，在线要求 APP_DB_PASSWORD；没有 bootstrap 的 loopback/标记检查。必须人工核对主机、3307、库名和归属，不能把默认值当已核验的实例。

## 操作前条件

1. 确认本项目独立实例，不操作已有 3306 或其他项目。
2. 读取当前 revision、表及约束；base 不自动意味着目标表不存在。已有同名表或迁移记录异常先调查，不直接 stamp 或重复建表。
3. 现有合法账户需具有 CREATE、ALTER、INDEX、REFERENCES 等所需权限；缺权限则报告，不自动 GRANT。
4. 对 analyst_app 使用兼容 mysqldump 创建受保护、Git 忽略备份。凭证采用受保护客户端配置等方式，不放入命令行或日志；检查退出码、非空、SQL 结构、归属记录和 SHA-256，保留原文件。
5. 备份导出检查不代替恢复演练；R3-B 实际恢复验证仍 NOT_VERIFIED。备份失败不迁移。

## 命令

在根目录使用独立环境，先核对 current 结果，再按单次授权执行目标 revision：

```powershell
.\.venv-r1\Scripts\python.exe -m alembic -c backend\alembic.ini current
.\.venv-r1\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade 0002
```

仅生成候选 SQL 的离线模式为：

```powershell
.\.venv-r1\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade 0002 --sql
```

离线生成不能证明在线权限、现有对象兼容或升级成功。已有 0002 实例不重复执行，不在未核对依赖时改用未来任意 head。

## 迁移后及失败边界

只读核对 revision=0002、三张应用表、主键/外键/索引/唯一约束、预期引擎，确认标记未变且演示库未改。不要发新分析 POST 验证迁移，它会带来额外模型、业务查询和记录。

MySQL DDL 可能隐式提交，不能假定整次可回滚。失败后保留备份和脱敏证据，仅只读核对 revision 与现有对象，不自动 downgrade、stamp、删表、重跑或删除幂等记录。0002 downgrade 删除请求表，属于破坏性操作，不是常规启动步骤。

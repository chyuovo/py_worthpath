# 数据库维护

旧项目迁移已结束，`database.py adopt`、旧结构对照和旧模型参考已删除。保留正常业务、网页备份导入、整库备份恢复及 Alembic 版本管理。

## 数据库 ER 图

以下三幅图覆盖 16 张业务表。同名实体表示同一张表。实体框内列出关键字段、数据库类型和中文含义，PK 表示主键，FK 表示外键。连线只展示数据库外键：靠近父表的双竖线表示必须关联一条记录，圆圈加竖线表示可以为空；子表端的圆圈加分叉表示可以有零到多条记录。

### 持仓、修订与转账

```mermaid
erDiagram
    User["用户（User）"] {
        char id PK "主键"
        varchar username "用户名"
        char baseCurrency "本位币"
        varchar role "角色"
    }
    Icon["图标（Icon）"] {
        char id PK "主键"
        char ownerId FK "所有者"
        varchar name "图标名称"
        tinyint shared "是否共享"
        datetime deletedAt "下架时间"
    }
    Position["持仓（Position）"] {
        char id PK "主键"
        char userId FK "所属用户"
        char iconId FK "图标"
        varchar name "持仓名称"
        varchar kind "持仓类型"
        varchar side "资产或负债"
        char currency "计价币种"
    }
    Revision["持仓修订（Revision）"] {
        char id PK "主键"
        char positionId FK "所属持仓"
        decimal amount "修订金额"
        datetime effectiveDate "生效时间"
        varchar reason "变动原因"
        int sequence "修订序号"
    }
    PositionLink["持仓关联（PositionLink）"] {
        char id PK "主键"
        char sourceId FK "来源持仓"
        char targetId FK "目标持仓"
    }
    Transfer["转账记录（Transfer）"] {
        char id PK "主键"
        char userId FK "所属用户"
        char sourceId FK "转出持仓"
        char targetId FK "转入持仓"
        decimal amount "转出金额"
        char sourceCurrency "转出币种"
        decimal received "到账金额"
        char targetCurrency "到账币种"
        decimal fee "手续费"
        datetime effectiveDate "生效时间"
    }
    Icon |o--o{ Position : "使用图标"
    User ||--o{ Position : "拥有持仓"
    Position ||--o{ Revision : "记录修订"
    Position ||--o{ PositionLink : "作为关联来源"
    Position ||--o{ PositionLink : "作为关联目标"
    User |o--o{ Icon : "拥有图标"
    Position ||--o{ Transfer : "作为转出持仓"
    Position ||--o{ Transfer : "作为转入持仓"
    User ||--o{ Transfer : "记录转账"
```

### 定期计划与估值

```mermaid
erDiagram
    User["用户（User）"] {
        char id PK "主键"
        varchar username "用户名"
        char baseCurrency "本位币"
        varchar role "角色"
    }
    Schedule["定期计划（Schedule）"] {
        char id PK "主键"
        char userId FK "所属用户"
        varchar name "计划名称"
        varchar operation "操作类型"
        char sourceId "来源持仓"
        char targetId "目标持仓"
        decimal amount "计划金额"
        datetime nextAt "下次执行时间"
        int intervalDays "间隔天数"
        tinyint enabled "是否启用"
    }
    ExchangeRate["汇率（ExchangeRate）"] {
        char id PK "主键"
        char userId FK "所属用户"
        char currency "原币种"
        char baseCurrency "本位币"
        decimal rate "汇率"
        date date "汇率日期"
    }
    MetalPrice["贵金属报价（MetalPrice）"] {
        char id PK "主键"
        char userId FK "所属用户"
        varchar metalType "金属类型"
        char currency "计价币种"
        decimal price "报价"
        date date "报价日期"
    }
    User ||--o{ ExchangeRate : "维护汇率"
    User ||--o{ Schedule : "设置计划"
    User ||--o{ MetalPrice : "维护报价"
```

### 登录与 Agent 授权

```mermaid
erDiagram
    User["用户（User）"] {
        char id PK "主键"
        varchar username "用户名"
        char baseCurrency "本位币"
        varchar role "角色"
    }
    Session["登录会话（Session）"] {
        char id PK "主键"
        char userId FK "所属用户"
        datetime lastActivity "最近活动时间"
        datetime expiresAt "到期时间"
    }
    WechatIdentity["微信身份绑定（WechatIdentity）"] {
        char id PK "主键"
        char userId FK "绑定用户"
        varchar appId "小程序标识"
        datetime createdAt "绑定时间"
    }
    AgentClient["授权客户端（AgentClient）"] {
        char id PK "主键"
        json metadata "客户端注册信息"
        datetime createdAt "注册时间"
    }
    AgentAuthorization["授权请求（AgentAuthorization）"] {
        char id PK "主键"
        char userId FK "授权用户"
        char clientId "客户端"
        varchar status "请求状态"
        datetime expiresAt "到期时间"
    }
    AgentGrant["授权连接（AgentGrant）"] {
        char id PK "主键"
        char userId FK "所属用户"
        char clientId "客户端"
        varchar name "连接名称"
        json scopes "权限范围"
        datetime revokedAt "撤销时间"
        datetime expiresAt "到期时间"
    }
    AgentOperation["操作记录（AgentOperation）"] {
        char id PK "主键"
        char userId FK "所属用户"
        char grantId "授权连接"
        varchar key "幂等键"
        varchar tool "工具名称"
        varchar status "操作状态"
        json result "执行结果"
    }
    AgentCall["调用审计（AgentCall）"] {
        char id PK "主键"
        char userId FK "所属用户"
        char grantId "授权连接"
        varchar tool "工具名称"
        varchar status "调用结果"
        datetime createdAt "调用时间"
    }
    User ||--o{ AgentCall : "留存调用记录"
    User |o--o{ AgentAuthorization : "发起授权"
    User ||--o{ AgentGrant : "持有连接"
    User ||--o{ AgentOperation : "提交操作"
    User ||--o{ Session : "建立会话"
    User ||--o{ WechatIdentity : "绑定微信身份"
```

`AgentClient` 保存 OAuth 客户端信息。授权请求和授权连接通过 `clientId` 关联它，数据库未声明该外键。同样由应用维护的引用还有 `Schedule` 的来源和目标持仓，以及 `Transfer` 的来源和目标修订记录。

## 手动删除已停用表

可清理的表只有：

- `_prisma_migrations`：旧 Prisma 迁移历史，不再被执行或读取。
- `AgentPolicy`：停用的旧授权策略，当前 MCP/OAuth 权限使用 AgentGrant 等表，不读取该表。

先构建并部署本次代码，然后备份当前生产数据库：

```sh
cd /opt/docker/py_worthpath
docker compose run --rm app python scripts/database.py backup
# 将输出的备份文件名替换到下面的命令；备份清单需与 gzip 一起保留。
docker compose run --rm app python scripts/database.py verify /app/backups/YOUR_BACKUP.sql.gz
```

备份校验通过后，在生产 MySQL 客户端中手动执行。先核对选中的数据库和实际表名：

```sql
SELECT DATABASE();
SHOW TABLES;
SELECT TABLE_NAME, CONSTRAINT_NAME, REFERENCED_TABLE_NAME
FROM information_schema.KEY_COLUMN_USAGE
WHERE REFERENCED_TABLE_SCHEMA = DATABASE()
  AND LOWER(REFERENCED_TABLE_NAME) IN ('agentpolicy', '_prisma_migrations');
```

上述外键查询应为空；有引用时不要继续。下面采用本地 MySQL 的小写表名，生产若显示 `AgentPolicy`，必须把 `agentpolicy` 替换为实际大小写。删表将永久删除旧策略和旧迁移记录，请保留完整备份。

```sql
DROP TABLE `_prisma_migrations`;
DROP TABLE `agentpolicy`;
```

不要删除 `alembic_version`，不要禁用外键检查，也不要删除其他表。其余 16 张业务表均有运行时用途，空表也可能用于会话、微信绑定、授权、幂等、待确认操作或审计。

清理后只读检查：

```sh
docker compose run --rm app python scripts/database.py check
docker compose run --rm app alembic current
```

已执行的 `0001_existing_schema` 和冻结基线保持不变；不得重新 stamp、重建业务表或修改历史版本。自动生成仅比较模型管理的表，不会自动删除模型外的表。后续真正需要删除其他表时，必须人工审查删除脚本。

本次仅只读核对了本地配置对应数据库，确认以上两表没有入向外键；没有访问生产数据库，也没有执行删表或结构修改。生产仍需执行上述核对。

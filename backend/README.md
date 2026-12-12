# 后端

本目录为独立 FastAPI 项目，不依赖前端、Node.js、pnpm 。

```powershell
cd E:\py_worthpath\backend
uv sync --frozen
# 本地 .env 不要覆盖
uv run python scripts/database.py check
uv run python scripts/run.py
```

默认端口 3100，OpenAPI 文档位于 /api/docs，MCP 位于 /mcp。环境配置由本目录 .env 读取。安装、空库初始化和后续字段变更步骤见上级 README。已停用表的手动清理见 ../docs/DATABASE.md。

目录：app 为 HTTP、认证、业务服务和 MCP/OAuth；alembic 为唯一结构迁移工具；assets 为内置图标；scripts 为启动、数据库备份与图标初始化；tests 包含离线边界回归和真实 MySQL 集成回归。具体模块职责、依赖与兼容策略见 [ARCHITECTURE.md](ARCHITECTURE.md)。金额使用 Decimal，数据库保留 UTC，业务日期使用 UTC+8。

默认管理员只在数据库没有管理员且显式配置强凭据时初始化，绝不覆盖现有用户。

## 回归测试

无需启动 API 或连接数据库的测试运行 `uv run pytest -m "not mysql" -q`。用 `uv run ruff check app tests` 和 `uv run ruff format --check app tests` 检查代码。

真实 MySQL 测试使用专用临时用户。在已配置的测试库上启动 API，再用 `TEST_API_URL` 指向该实例并运行 `uv run pytest -m mysql -q`。运行全部测试可用 `uv run pytest -q`。数据库不可用时，仅运行离线测试和 `uv run pytest -m mysql --collect-only -q`。

## 客户端接口

变化记录和资金往来按北京时间筛选。翻页时沿用返回的 `nextCursor` 和原筛选条件，变更筛选后从第一页开始。定时计划列表 `GET /api/schedules` 增加 `sourceName`、`sourceCurrency`、`targetName`、`targetCurrency`，支出计划的目标字段为空。名称和币种来自可见账户联查，无需新增数据库列。执行计划只在账本内生成记录。

公开注册使用 `POST /api/auth/register`，接收 `username` 和 `password`。注册与登录共用限流，账号重名时返回 `409`。成功后返回 `201` 并建立会话，客户端可继续请求 `/api/auth/me`。注册沿用现有用户和会话表。

客户端在注册或登录时发送 `X-WorthPath-Auth: bearer`，取得 `accessToken` 和 `tokenType` 后，通过 `Authorization: Bearer <token>` 认证。修改密码会返回新的 `accessToken`，退出会撤销当前令牌。Token 请求支持跨域预检且不附带 Cookie 凭据，访问和过期检查与现有会话共用同一套规则。网页版 Cookie 登录使用 `WEB_ORIGIN` 白名单。

微信小程序登录使用 `GET /api/auth/wechat` 查询配置状态，`POST /api/auth/wechat` 用一次性微信登录凭证登录、绑定已有账号或创建独立账号。独立账号可调用 `POST /api/auth/wechat/credentials`，经当前会话和同一个微信身份确认后设置首个账号密码。每个 AppID 下，同一个微信和同一个 WorthPath 账号只能各绑定一次。

升级时执行 `alembic upgrade head` 创建 `WechatIdentity`（版本 `0003_wechat_identity`）。在服务端环境同时设置 `WECHAT_APP_ID`、`WECHAT_APP_SECRET` 后重启，AppID 应与小程序一致。绑定表保存身份摘要和本地用户映射，登录会话继续使用 `wp_session`。

整库恢复仅允许明确准备的空 MySQL：先核实本地 .env 的目标连接，再运行下列命令。程序拒绝对有任何表的数据库恢复，不提供强制覆盖开关。

```powershell
uv run python scripts/database.py verify .\backups\YOUR_BACKUP.sql.gz
uv run python scripts/database.py restore-empty .\backups\YOUR_BACKUP.sql.gz
uv run python scripts/database.py check
```

失败时保留现场及原备份，不自动删表。恢复到不同操作系统的 MySQL 前，需人工核对 lower_case_table_names 及原备份表名大小写策略。

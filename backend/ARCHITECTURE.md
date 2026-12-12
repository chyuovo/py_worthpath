# 后端结构

`app.main:app` 继续作为 ASGI 入口。`create_app()` 只负责组装应用；已有客户端、Docker 命令、MCP/OAuth 地址和 Alembic 导入入口保持兼容。

## 职责与依赖

```text
main.py → http/application.py
             ├── lifecycle.py      配置校验、后台任务启动/退出
             ├── security.py       Host/Origin、CORS、安全响应头
             ├── errors.py         统一错误响应与状态码
             └── routing.py        HTTP 清单、协议路由注册顺序
                    ↓
                endpoint.py        读取一次请求并协调每次尝试
                    ├── body.py     JSON、表单和文件的流量与大小限制
                    ├── workers.py  同步事务的线程池执行与锁冲突退避
                    ├── execution.py 认证、事务与返回值转换
                    │   └── dispatch.py → handlers/ → 领域业务模块
                    └── audit.py    事务失败后的 Agent 审计

                mcp.py / oauth.py / agent_files.py
                    └── 协议适配、授权与受限文件传输
```

`http/dispatch.py` 按 HTTP 方法与路由模板建立只读映射，重复路由或未知业务模块会在初始化时报告。`http/handlers/` 只把路由参数映射到业务函数。`agent_tools.HANDLERS` 使用授权上下文直接调用相同业务服务。账户统计、配对转账、历史重算等规则位于 `portfolio.py`、`transfers.py`、`calculation.py` 等领域模块。

`database.py` 是事务边界。一次请求的认证、业务变更、flush、提交或回滚属于同一工作单元。只对 MySQL 1205/1213 重试整笔事务，最多执行四次，保留相同请求参数和幂等键，每次使用独立的响应对象。Agent 文件上传前后分别检查授权和票据，接收文件期间不持有数据库连接。

## 账本与计划

- `pagination.LedgerPage` 统一处理变化记录与资金往来的日期、项目、页长和游标。查询按发生时间及唯一键倒序排列，多取一行判断是否还有下一页。`queries.history` 查询每条记录的真实前值，时间或分页筛选不会截断前值查询。
- `schemas.ScheduleInput` 由计划编辑与备份校验共用。写入前按稳定顺序锁定本人账户，并校验可见性、归档状态、账户类型和币种。列表联查账户名称和币种。单批最多执行 20 项，末页恰好 20 项时不会无故触发再取一批。

## 模型与迁移

`models/base.py` 提供唯一的 `Base` 和 UTC 毫秒时间默认值，其他模型按领域拆分：

- `identity.py`：用户、网页登录会话。
- `agents.py`：Agent 客户端、授权、连接、操作、审计。
- `portfolio.py`：账户/资产/债务、金额历史、关联、配对资金往来。
- `automation.py`：定时计划。
- `reference.py`：汇率、图标、贵金属参考价。

`from app.models import Base, User, ...` 仍然有效，包入口注册业务表。拆分前既有 15 张表由 DDL 指纹覆盖；微信登录通过 `0003_wechat_identity` 新增独立绑定表。

## 备份

`backup/` 的稳定入口继续提供 `data/fingerprint/pack/unpack/validate/uploads`：

- `export.py`：读取完整的本人数据及账目指纹。
- `archive.py`：ZIP v9 编解码、清单和 SHA-256 校验。
- `validation.py`：金额、字段、跨项目关联、配对历史及计划校验。
- `state.py` 在最外层事务提交后发布预览，把文件绑定到用户和会话，有效期 15 分钟。同一个预览同时只允许一次恢复。成功提交后清理文件，回滚后释放占用，过期文件由维护任务清理。

`backup_restore.py` 保留追加导入、冲突检查、事务写入和清空流程，使用显式依赖，不再通过通配导入获得压缩包模块的内部变量。

## 契约资源

`contracts/openapi.json` 与 `contracts/mcp.json` 为完整、可读的版本化资源。通过 Python 标准库 `importlib.resources` 从应用包读取，不访问前端、数据库或网络。`openapi_contract.DOCUMENT`、`mcp_contracts.CONTRACTS` 为兼容导出；Docker 的 `COPY backend/app ./app` 会同时带入资源。

修改协议时同时更新资源和实现，审查 `test_structure.py` 中冻结的契约摘要。模型的冻结摘要包含既有表的 MySQL 建表与索引 DDL，可检测字段、精度、外键和注释等意外变化。新增表通过 Alembic 迁移回归核对。

## 验证

不连接数据库的回归：

```sh
python -m pytest -m "not mysql" -q
python -m pytest -m mysql --collect-only -q
ruff check app tests
ruff format --check app tests
```

完整真实 MySQL 回归仍使用 `python -m pytest -q`，要求配置的 MySQL 可访问，并先启动对应 API。`TEST_API_URL` 可指定验收实例，后台公共报价可在该实例进程临时关闭，避免触及已有用户。数据库不可达时不创建替代数据库、不执行迁移、不把离线回归称为完整集成验收。

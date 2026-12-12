# 前端

本目录为独立 React/Vite 项目，不引用后端源码、虚拟环境或配置文件。

```powershell
cd E:\py_worthpath\frontend
pnpm install --frozen-lockfile
if (!(Test-Path .env)) { Copy-Item .env.example .env }
pnpm dev
```

默认网页端口为 5173；本目录 .env 中的 WEB_API_PROXY 指向后端（默认 http://127.0.0.1:3100）。不需要安装 Python 或后端依赖即可安装、构建前端；业务运行时需可访问 HTTP API。

检查命令：pnpm test、pnpm typecheck、pnpm build。构建产物 dist、node_modules、真实 .env 和日志均不提交。

## 页面与数据

网页首次打开使用浅色主题，可在设置中选择浅色、深色或跟随系统。主题和语言保存在本机。总览的金额显隐只影响显示，访问隐藏项目仍需要验证密码。

- `App.tsx` 编排登录、导航和当前页面。可见菜单与跳转回退规则在 `navigation.ts`，会话和隐藏项目解锁期限由 `session.ts` 处理。
- `Dashboard.tsx`、`dashboard-data.ts` 负责总览和趋势。趋势或最近记录加载失败时，可以单独重试。日历按月和按日读取，缺少汇率时不显示不完整的月合计。
- `HistoryFilters.tsx`、`HistoryTable.tsx` 与 `ledger-filters.ts` 负责筛选、翻页与明细。筛选使用北京时间。新增页面请求时应丢弃旧筛选条件或旧会话的迟到响应。
- `MovementForm.tsx`、`movement.ts` 处理转账、借贷和还款。金额使用十进制字符串。转账遇到结果不确定时，`SubmissionRecovery.tsx` 沿用原编号和原参数重试。记余额和新增项目先引导核对，避免重复提交。
- `DeferredPanels.tsx` 按需加载图标库、助手、管理等页面。发布后旧标签页加载分包失败时，页面提供重新加载入口。

回归时同时检查窄屏与桌面布局。重点覆盖空账本首次新增、反复点击当前导航、只读角色、超时后核对或重试、隐藏解锁到期以及跨日筛选。

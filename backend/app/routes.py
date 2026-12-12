# 原控制器实际路由清单；应用启动无需外部文档或前端文件。
ROUTES = [
    {"method": "GET", "path": "/api/admin/users", "source": "apps/api/src/admin.ts"},
    {"method": "POST", "path": "/api/admin/users", "source": "apps/api/src/admin.ts"},
    {
        "method": "PATCH",
        "path": "/api/admin/users/:id",
        "source": "apps/api/src/admin.ts",
    },
    {
        "method": "DELETE",
        "path": "/api/admin/users/:id",
        "source": "apps/api/src/admin.ts",
    },
    {"method": "GET", "path": "/api/health", "source": "apps/api/src/auth.ts"},
    {"method": "POST", "path": "/api/auth/register", "source": "apps/api/src/auth.ts"},
    {"method": "POST", "path": "/api/auth/login", "source": "apps/api/src/auth.ts"},
    {"method": "GET", "path": "/api/auth/wechat", "source": "app/wechat.py"},
    {"method": "POST", "path": "/api/auth/wechat", "source": "app/wechat.py"},
    {
        "method": "POST",
        "path": "/api/auth/wechat/credentials",
        "source": "app/wechat.py",
    },
    {"method": "GET", "path": "/api/auth/me", "source": "apps/api/src/auth.ts"},
    {
        "method": "PATCH",
        "path": "/api/auth/credentials",
        "source": "apps/api/src/auth.ts",
    },
    {"method": "POST", "path": "/api/auth/activity", "source": "apps/api/src/auth.ts"},
    {"method": "POST", "path": "/api/auth/reveal", "source": "apps/api/src/auth.ts"},
    {"method": "POST", "path": "/api/auth/lock", "source": "apps/api/src/auth.ts"},
    {"method": "POST", "path": "/api/auth/logout", "source": "apps/api/src/auth.ts"},
    {"method": "GET", "path": "/api/backup", "source": "apps/api/src/backup.ts"},
    {
        "method": "POST",
        "path": "/api/backup/upload",
        "source": "apps/api/src/backup.ts",
    },
    {
        "method": "POST",
        "path": "/api/backup/import-file",
        "source": "apps/api/src/backup.ts",
    },
    {
        "method": "GET",
        "path": "/api/backup/clear-status",
        "source": "apps/api/src/backup.ts",
    },
    {"method": "POST", "path": "/api/backup/clear", "source": "apps/api/src/backup.ts"},
    {"method": "GET", "path": "/api/calendar", "source": "apps/api/src/calendar.ts"},
    {
        "method": "GET",
        "path": "/api/calendar/day",
        "source": "apps/api/src/calendar.ts",
    },
    {"method": "GET", "path": "/api/icons", "source": "apps/api/src/icons.ts"},
    {
        "method": "GET",
        "path": "/api/icons/:id/image",
        "source": "apps/api/src/icons.ts",
    },
    {"method": "POST", "path": "/api/icons/upload", "source": "apps/api/src/icons.ts"},
    {"method": "GET", "path": "/api/metals", "source": "apps/api/src/metals.ts"},
    {
        "method": "POST",
        "path": "/api/metals/holdings",
        "source": "apps/api/src/metals.ts",
    },
    {
        "method": "POST",
        "path": "/api/metals/refresh",
        "source": "apps/api/src/metals.ts",
    },
    {"method": "PUT", "path": "/api/metals/:id", "source": "apps/api/src/metals.ts"},
    {
        "method": "POST",
        "path": "/api/metals/:id/value",
        "source": "apps/api/src/metals.ts",
    },
    {"method": "GET", "path": "/api/positions", "source": "apps/api/src/portfolio.ts"},
    {
        "method": "GET",
        "path": "/api/positions/:id",
        "source": "apps/api/src/portfolio.ts",
    },
    {"method": "GET", "path": "/api/history", "source": "apps/api/src/portfolio.ts"},
    {
        "method": "GET",
        "path": "/api/positions/:id/history",
        "source": "apps/api/src/portfolio.ts",
    },
    {"method": "GET", "path": "/api/trend", "source": "apps/api/src/portfolio.ts"},
    {"method": "POST", "path": "/api/positions", "source": "apps/api/src/portfolio.ts"},
    {
        "method": "PATCH",
        "path": "/api/positions/:id",
        "source": "apps/api/src/portfolio.ts",
    },
    {
        "method": "PATCH",
        "path": "/api/positions/:id/inclusion",
        "source": "apps/api/src/portfolio.ts",
    },
    {
        "method": "PATCH",
        "path": "/api/positions/:id/repayment-mark",
        "source": "apps/api/src/portfolio.ts",
    },
    {
        "method": "GET",
        "path": "/api/positions/:id/deletion",
        "source": "apps/api/src/portfolio.ts",
    },
    {
        "method": "DELETE",
        "path": "/api/positions/:id",
        "source": "apps/api/src/portfolio.ts",
    },
    {
        "method": "POST",
        "path": "/api/positions/:id/revisions",
        "source": "apps/api/src/portfolio.ts",
    },
    {
        "method": "PUT",
        "path": "/api/positions/:id/revisions/:revisionId",
        "source": "apps/api/src/portfolio.ts",
    },
    {
        "method": "DELETE",
        "path": "/api/positions/:id/revisions/:revisionId",
        "source": "apps/api/src/portfolio.ts",
    },
    {
        "method": "PUT",
        "path": "/api/positions/:id/links",
        "source": "apps/api/src/portfolio.ts",
    },
    {"method": "GET", "path": "/api/overview", "source": "apps/api/src/portfolio.ts"},
    {"method": "GET", "path": "/api/settings", "source": "apps/api/src/rates.ts"},
    {"method": "PATCH", "path": "/api/settings", "source": "apps/api/src/rates.ts"},
    {"method": "POST", "path": "/api/rates/refresh", "source": "apps/api/src/rates.ts"},
    {"method": "GET", "path": "/api/schedules", "source": "apps/api/src/schedules.ts"},
    {"method": "POST", "path": "/api/schedules", "source": "apps/api/src/schedules.ts"},
    {
        "method": "PUT",
        "path": "/api/schedules/:id",
        "source": "apps/api/src/schedules.ts",
    },
    {
        "method": "PATCH",
        "path": "/api/schedules/:id",
        "source": "apps/api/src/schedules.ts",
    },
    {
        "method": "DELETE",
        "path": "/api/schedules/:id",
        "source": "apps/api/src/schedules.ts",
    },
    {
        "method": "POST",
        "path": "/api/schedules/run",
        "source": "apps/api/src/schedules.ts",
    },
    {"method": "GET", "path": "/api/transfers", "source": "apps/api/src/transfers.ts"},
    {
        "method": "GET",
        "path": "/api/transfers/revision/:revisionId",
        "source": "apps/api/src/transfers.ts",
    },
    {
        "method": "PUT",
        "path": "/api/transfers/:id",
        "source": "apps/api/src/transfers.ts",
    },
    {
        "method": "DELETE",
        "path": "/api/transfers/:id",
        "source": "apps/api/src/transfers.ts",
    },
    {"method": "POST", "path": "/api/transfers", "source": "apps/api/src/transfers.ts"},
    {"method": "GET", "path": "/api/agent", "source": "apps/api/src/mcp/management.ts"},
    {
        "method": "POST",
        "path": "/api/agent/tokens",
        "source": "apps/api/src/mcp/management.ts",
    },
    {
        "method": "PATCH",
        "path": "/api/agent/connections/:id",
        "source": "apps/api/src/mcp/management.ts",
    },
    {
        "method": "DELETE",
        "path": "/api/agent/connections/:id",
        "source": "apps/api/src/mcp/management.ts",
    },
    {
        "method": "GET",
        "path": "/api/agent/authorizations/:id",
        "source": "apps/api/src/mcp/management.ts",
    },
    {
        "method": "POST",
        "path": "/api/agent/authorizations/:id",
        "source": "apps/api/src/mcp/management.ts",
    },
    {
        "method": "GET",
        "path": "/api/agent/drafts",
        "source": "apps/api/src/mcp/management.ts",
    },
    {
        "method": "POST",
        "path": "/api/agent/operations/confirm-batch",
        "source": "apps/api/src/mcp/management.ts",
    },
    {
        "method": "GET",
        "path": "/api/agent/operations/:id",
        "source": "apps/api/src/mcp/management.ts",
    },
    {
        "method": "POST",
        "path": "/api/agent/operations/:id",
        "source": "apps/api/src/mcp/management.ts",
    },
]

# 管理后台共享图标：仅管理员可下架和恢复，不物理删除图片。
ROUTES.extend(
    [
        {"method": "GET", "path": "/api/admin/icons"},
        {"method": "DELETE", "path": "/api/admin/icons/:id"},
        {"method": "POST", "path": "/api/admin/icons/:id/restore"},
    ]
)

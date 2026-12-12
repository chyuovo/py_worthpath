"""Resolve each stable route to one domain at startup for the REST transport."""

import re
from types import MappingProxyType

from ..common import fail
from ..routes import ROUTES
from .handlers import (
    admin,
    admin_icons,
    agent,
    auth,
    backup,
    calendar,
    icons,
    metals,
    portfolio,
    schedules,
    settings,
    transfers,
)

# Only registered (method, template) pairs can be called. Prefixes choose the
# owner at registration time and are never matched against raw request paths.
_OWNERS = {
    "admin/users": admin.dispatch,
    "admin/icons": admin_icons.dispatch,
    "agent": agent.dispatch,
    "auth": auth.dispatch,
    "health": auth.dispatch,
    "backup": backup.dispatch,
    "calendar": calendar.dispatch,
    "history": portfolio.dispatch,
    "overview": portfolio.dispatch,
    "positions": portfolio.dispatch,
    "trend": portfolio.dispatch,
    "icons": icons.dispatch,
    "metals": metals.dispatch,
    "rates": settings.dispatch,
    "settings": settings.dispatch,
    "schedules": schedules.dispatch,
    "transfers": transfers.dispatch,
}


def build_registry(routes):
    handlers = {}
    for entry in routes:
        template = re.sub(r":(\w+)", r"{\1}", entry["path"])
        parts = template.removeprefix("/api/").split("/")
        domain = "/".join(parts[:2]) if parts[0] == "admin" else parts[0]
        key = entry["method"], template
        if domain not in _OWNERS or not template.startswith("/api/"):
            raise ValueError(f"Missing route owner for {key}")
        if key in handlers:
            raise ValueError(f"Duplicate route {key}")
        handlers[key] = _OWNERS[domain]
    return MappingProxyType(handlers)


ROUTE_HANDLERS = build_registry(ROUTES)


def dispatch(s, r, request, response, body):
    key = request.method, request.scope["route"].path
    handler = ROUTE_HANDLERS.get(key)
    if not handler:
        fail("接口不存在", 404)
    result = handler(s, r, request, response, body)
    if result is NotImplemented:
        fail("接口不存在", 404)
    return result

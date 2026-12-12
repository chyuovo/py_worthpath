# MCP 与 HTTP 复用业务服务；分页、金额和隐藏权限遵守相同规则。
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass
from types import MappingProxyType

from jsonschema import Draft202012Validator, FormatChecker, validators
from sqlalchemy.orm import Session

from . import (
    agent_files,
    calendar,
    icons,
    metals,
    oauth,
    portfolio,
    queries,
    schedules,
    settings,
    transfers,
)
from .auth import Context
from .common import fail, today
from .mcp_contracts import CONTRACTS
from .models import AgentGrant

TOOLS = {t["name"]: t for t in CONTRACTS["tools"]}


def default_properties(validator, properties, instance, schema):
    if isinstance(instance, dict):
        for key, subschema in properties.items():
            if "default" in subschema:
                instance.setdefault(key, deepcopy(subschema["default"]))
    yield from Draft202012Validator.VALIDATORS["properties"](
        validator, properties, instance, schema
    )


Validator = validators.extend(Draft202012Validator, {"properties": default_properties})


def validate(name, params):
    if name not in TOOLS:
        fail("未知工具")
    if not isinstance(params, dict):
        fail("工具参数必须为对象")
    # PATCH defaults in the published schema support older callers. Validate
    # against them, but never treat an omitted field as an instruction to clear it.
    submitted = params.get("data") if name == "position_update" else None
    params = deepcopy(params)
    errors = list(
        Validator(
            TOOLS[name]["inputSchema"], format_checker=FormatChecker()
        ).iter_errors(params)
    )
    if errors:
        fail("；".join(".".join(map(str, e.path)) + ": " + e.message for e in errors))
    if isinstance(submitted, dict):
        params["data"] = {key: params["data"][key] for key in submitted}
    return params


def page(items, p):
    offset = p.get("offset", 0)
    limit = p.get("limit", 50)
    return dict(
        items=items[offset : offset + limit],
        total=len(items),
        nextOffset=offset + limit if offset + limit < len(items) else None,
    )


@dataclass(frozen=True, slots=True)
class ToolContext:
    session: Session
    user: Context
    grant: AgentGrant


def _positions(ctx: ToolContext, params):
    rows = portfolio.list_positions(ctx.session, ctx.user, params.get("kind"))
    matches = [
        row
        for row in rows
        if (not params.get("q") or params["q"] in row["name"])
        and all(
            key not in params or params[key] == row[key]
            for key in ("archived", "side", "currency", "groupName")
        )
    ]
    matches.sort(
        key=lambda row: (
            row["name"] if params.get("order") == "name" else "",
            row["id"],
        )
    )
    return page(matches, params)


def _with_page(data, params):
    return {**data, **page(data["items"], params)}


# Each adapter accepts validated tool parameters. HTTP routes independently
# adapt their own input to these same services, with no synthetic request.
ToolHandler = Callable[[ToolContext, dict], object]
HANDLERS: MappingProxyType[str, ToolHandler] = MappingProxyType(
    {
        "positions_list": _positions,
        "position_get": lambda c, p: portfolio.detail(c.session, c.user, p["id"]),
        "position_create": lambda c, p: portfolio.create(c.session, c.user, p),
        "position_update": lambda c, p: portfolio.edit(
            c.session, c.user, p["id"], p["data"]
        ),
        "balance_record": lambda c, p: portfolio.revise(
            c.session, c.user, p["id"], p["data"]
        ),
        "history_list": lambda c, p: queries.history(c.session, c.user, p),
        "history_update": lambda c, p: portfolio.revise(
            c.session, c.user, p["id"], p["data"], p["revisionId"]
        ),
        "history_delete": lambda c, p: portfolio.delete_revision(
            c.session, c.user, p["id"], p["revisionId"]
        ),
        "debt_links_set": lambda c, p: portfolio.links(
            c.session, c.user, p["id"], {"targetIds": p["targetIds"]}
        ),
        "overview_get": lambda c, p: _with_page(
            portfolio.overview(c.session, c.user), p
        ),
        "trend_get": lambda c, p: portfolio.trend_data(c.session, c.user, p),
        "movements_list": lambda c, p: transfers.list_transfers(c.session, c.user, p),
        "movement_by_revision": lambda c, p: transfers.by_revision(
            c.session, c.user, p["revisionId"]
        ),
        "movement_create": lambda c, p: transfers.execute(c.session, c.user, p),
        "movement_update": lambda c, p: transfers.change(
            c.session, c.user, p["id"], p["data"]
        ),
        "movement_delete": lambda c, p: transfers.change(
            c.session, c.user, p["id"], None
        ),
        "calendar_month": lambda c, p: calendar.month_summary(
            c.session, c.user, p.get("month", today()[:7])
        ),
        "calendar_day": lambda c, p: _with_page(
            calendar.day_summary(c.session, c.user, p.get("date", today())), p
        ),
        "schedules_list": lambda c, p: page(schedules.list_plans(c.session, c.user), p),
        "schedule_create": lambda c, p: schedules.create(c.session, c.user, p),
        "schedule_update": lambda c, p: schedules.replace(
            c.session, c.user, p["id"], p["data"]
        ),
        "schedule_toggle": lambda c, p: schedules.toggle(
            c.session, c.user, p["id"], {"enabled": p["enabled"]}
        ),
        "schedule_delete": lambda c, p: schedules.remove(c.session, c.user, p["id"]),
        "schedules_run": lambda c, p: schedules.run(c.session, c.user, True),
        "settings_get": lambda c, p: settings.settings(c.session, c.user, "true"),
        "settings_update": lambda c, p: settings.update_settings(c.session, c.user, p),
        "metal_holding_create": lambda c, p: metals.create_holding(
            c.session, c.user, p
        ),
        "metals_prices": lambda c, p: metals.prices(c.session, c.user),
        "metal_configure": lambda c, p: metals.configure_holding(
            c.session, c.user, p["id"], p["data"]
        ),
        "metal_value": lambda c, p: metals.value(c.session, c.user, p["id"], True),
        "icons_list": lambda c, p: icons.list_icons(c.session, c.user, p),
        "icon_publish": lambda c, p: agent_files.publish(c.session, c.grant, p),
    }
)


def run(s, g, name, p):
    user = oauth.context(s, g, TOOLS[name]["scope"] != "read")
    return HANDLERS[name](ToolContext(s, user, g), p)

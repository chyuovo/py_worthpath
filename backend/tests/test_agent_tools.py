"""Agent parameters go directly to the same ledger services REST uses."""

from types import SimpleNamespace

import pytest

from app import agent_tools, calendar, oauth, portfolio, schedules, settings, transfers
from app.http import dispatch

SESSION = object()
GRANT = SimpleNamespace(userId="test")
PRINCIPAL = SimpleNamespace(userId="test", revealed=False, agent=True)


@pytest.fixture
def modes(monkeypatch):
    calls = []

    def context(session, grant, writing):
        assert session is SESSION and grant is GRANT
        calls.append(writing)
        return PRINCIPAL

    monkeypatch.setattr(oauth, "context", context)
    monkeypatch.setattr(
        dispatch,
        "dispatch",
        lambda *_: pytest.fail("Unexpected synthetic HTTP request"),
    )
    return calls


@pytest.mark.parametrize(
    "name,module,service,params,expected",
    [
        ("position_get", portfolio, "detail", {"id": "p"}, ("p",)),
        (
            "position_update",
            portfolio,
            "edit",
            {"id": "p", "data": {"notes": "ok"}},
            ("p", {"notes": "ok"}),
        ),
        (
            "history_update",
            portfolio,
            "revise",
            {"id": "p", "revisionId": "h", "data": {"amount": "2"}},
            ("p", {"amount": "2"}, "h"),
        ),
        (
            "debt_links_set",
            portfolio,
            "links",
            {"id": "p", "targetIds": ["a"]},
            ("p", {"targetIds": ["a"]}),
        ),
        (
            "movements_list",
            transfers,
            "list_transfers",
            {"limit": 5, "cursor": "abc"},
            ({"limit": 5, "cursor": "abc"},),
        ),
        ("movement_delete", transfers, "change", {"id": "m"}, ("m", None)),
        (
            "schedule_toggle",
            schedules,
            "toggle",
            {"id": "plan", "enabled": False},
            ("plan", {"enabled": False}),
        ),
        ("schedules_run", schedules, "run", {}, (True,)),
        ("settings_get", settings, "settings", {}, ("true",)),
        (
            "settings_update",
            settings,
            "update_settings",
            {"showNotes": False},
            ({"showNotes": False},),
        ),
    ],
)
def test_tool_adapters_call_the_service_once(
    monkeypatch, modes, name, module, service, params, expected
):
    args = []

    def invoke(*values):
        args.append(values)
        return {"ok": True}

    monkeypatch.setattr(module, service, invoke)
    assert agent_tools.run(SESSION, GRANT, name, params) == {"ok": True}
    assert args == [(SESSION, PRINCIPAL, *expected)]
    assert modes == [agent_tools.TOOLS[name]["scope"] != "read"]


def test_agent_pages_keep_metadata_and_filter_before_paging(monkeypatch, modes):
    rows = [
        {"id": "b", "name": "备用", "archived": False},
        {"id": "a", "name": "工资", "archived": False},
        {"id": "c", "name": "旧", "archived": True},
    ]
    monkeypatch.setattr(portfolio, "list_positions", lambda *_: rows)
    monkeypatch.setattr(
        calendar,
        "day_summary",
        lambda s, r, day: {"items": rows, "date": day, "baseCurrency": "CNY"},
    )
    monkeypatch.setattr(schedules, "list_plans", lambda *_: rows)
    params = {"limit": 1, "offset": 1}
    positions = agent_tools.run(
        SESSION, GRANT, "positions_list", {**params, "archived": False}
    )
    assert positions == {"items": [rows[0]], "total": 2, "nextOffset": None}
    detail = agent_tools.run(
        SESSION, GRANT, "calendar_day", {**params, "date": "2025-03-01"}
    )
    page = {"items": [rows[1]], "total": 3, "nextOffset": 2}
    assert detail == {**page, "date": "2025-03-01", "baseCurrency": "CNY"}
    assert agent_tools.run(SESSION, GRANT, "schedules_list", params) == page
    assert modes == [False, False, False]


def test_every_published_business_tool_has_one_adapter():
    assert set(agent_tools.HANDLERS) == set(agent_tools.TOOLS)

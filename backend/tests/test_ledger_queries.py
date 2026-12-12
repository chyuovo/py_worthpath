"""Check ledger query count, MySQL SQL and result formatting without a live database."""

from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import mysql

from app.models import Position, Revision, Transfer
from app.portfolio import trend_data
from app.queries import history
from app.transfers import list_transfers

WHEN = datetime(2025, 2, 28, 16, 15)
USER = SimpleNamespace(userId=str(uuid4()), revealed=False)


class PageSession:
    """A single expected round trip. Additional reads fail the test."""

    def __init__(self, *rows):
        self.rows = list(rows)
        self.statement = None

    def execute(self, stmt):
        assert self.statement is None
        self.statement = stmt.compile(dialect=mysql.dialect())
        return self

    def all(self):
        return self.rows


def test_history_uses_previous_balance_before_range_and_stable_cursor():
    p = Position(
        id=str(uuid4()), name="储蓄", side="asset", kind="account", currency="CNY"
    )
    rev = Revision(
        id=str(uuid4()),
        sequence=16,
        positionId=p.id,
        amount=Decimal("5.12345678"),
        notes="",
        reason="balance",
        effectiveDate=WHEN,
    )
    s = PageSession((rev, p, Decimal("0.00000001")), (None, None, None))
    filters = {
        "limit": "1",
        "positionId": p.id,
        "from": "2025-03-01",
        "to": "2025-03-01",
    }
    result = history(s, USER, filters)
    [item] = result["items"]
    assert result["revealed"] is False
    assert item["before"] == "1e-8"
    assert item["after"] == "5.12345678"
    assert item["delta"] == "5.12345677"
    assert item["date"] == "2025-03-01"
    sql = str(s.statement)
    assert "hidden IS false" in sql
    assert "JOIN" in sql and "sequence" in sql
    assert USER.userId in s.statement.params.values()
    assert p.id in s.statement.params.values()
    assert datetime(2025, 2, 28, 16) in s.statement.params.values()
    assert datetime(2025, 3, 1, 16) in s.statement.params.values()
    assert result["nextCursor"]
    s = PageSession((rev, p, None))
    end = history(s, USER, {**filters, "cursor": result["nextCursor"]})
    assert end["nextCursor"] is None
    assert end["items"][0]["before"] == "0"
    assert WHEN in s.statement.params.values()
    assert 16 in s.statement.params.values()
    assert "sequence <" in str(s.statement)


def test_transfers_load_both_visible_names_in_one_query_and_keep_uuid_cursor():
    source = Position(id=str(uuid4()), name="银行", kind="account")
    target = Position(id=str(uuid4()), name="借款", kind="debt")
    t = Transfer(
        id=str(uuid4()),
        sourceId=source.id,
        targetId=target.id,
        operation="repay",
        effectiveDate=WHEN,
        amount=Decimal("100"),
    )
    s = PageSession((t, source, target), (None, None, None))
    result = list_transfers(s, USER, {"limit": 1, "positionId": target.id})
    [item] = result["items"]
    assert "userId" not in item and "importedFromId" not in item
    assert item["source"] == {"name": "银行", "kind": "account"}
    assert item["target"] == {"name": "借款", "kind": "debt"}
    assert item["operation"] == "repay"
    assert str(s.statement).count("hidden IS false") == 2
    assert target.id in s.statement.params.values()
    assert result["nextCursor"]
    second = PageSession()
    assert list_transfers(second, USER, {"cursor": result["nextCursor"]}) == {
        "items": [],
        "nextCursor": None,
        "revealed": False,
    }
    assert t.id in second.statement.params.values()
    assert WHEN in second.statement.params.values()
    with pytest.raises(HTTPException) as exc:
        history(PageSession(), USER, {"cursor": result["nextCursor"]})
    assert exc.value.status_code == 400


@pytest.mark.parametrize("read", [history, list_transfers])
@pytest.mark.parametrize(
    "query",
    [
        {"limit": 0},
        {"limit": "101"},
        {"limit": True},
        {"limit": 1.7},
        {"positionId": 1},
        {"positionId": False},
        {"cursor": []},
        {"positionId": "invalid"},
        {"from": "2025-02-29"},
        {"to": "2025-01-01T09:00"},
        {"from": "2025-03-02", "to": "2025-03-01"},
        {"from": "0001-01-01"},
        {"to": "9999-12-31"},
        {"unexpected": 1},
        {"cursor": "not-a-cursor"},
        {"cursor": "x" * 513},
    ],
)
def test_invalid_page_parameters_are_rejected_before_query(read, query):
    s = PageSession()
    with pytest.raises(HTTPException) as exc:
        read(s, USER, query)
    assert exc.value.status_code == 400
    assert s.statement is None


@pytest.mark.parametrize("bad", ["2025-01-01T12:30", "2025-02-29", "0001-01-01"])
def test_trends_require_calendar_dates(bad):
    with pytest.raises(HTTPException) as exc:
        trend_data(PageSession(), USER, {"from": bad, "to": "2025-03-01"})
    assert exc.value.status_code == 400


def test_edit_keeps_unsubmitted_visibility_and_memo(monkeypatch):
    from app import portfolio

    p = Position(
        id=str(uuid4()),
        name="原账户",
        kind="account",
        category="bank",
        side="asset",
        notes="保留备注",
        archived=True,
        hidden=True,
        included=False,
    )
    monkeypatch.setattr(portfolio, "own", lambda *_: p)
    portfolio.edit(None, USER, p.id, {"name": "改名", "category": "bank"})
    assert p.name == "改名"
    assert p.notes == "保留备注" and p.archived and p.hidden and not p.included
    portfolio.edit(
        None,
        USER,
        p.id,
        {
            "name": "改名",
            "category": "bank",
            "notes": "",
            "archived": False,
            "hidden": False,
            "included": True,
        },
    )
    assert p.notes == "" and not p.archived and not p.hidden and p.included

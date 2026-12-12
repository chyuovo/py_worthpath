"""Exercise the existing portfolio contracts using rows and compiled MySQL statements."""

from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import mysql

from app import agent_operations, agent_tools, portfolio, queries, transfers
from app.common import digest, row
from app.models import Position, PositionLink, Revision, Transfer, User

USER = SimpleNamespace(userId=str(uuid4()), revealed=False)
DAY = "2026-02-01"
MIDNIGHT = datetime(2026, 1, 31, 16)


class Result(list):
    def all(self):
        return self

    def one_or_none(self):
        assert len(self) <= 1
        return self[0] if self else None


class Reads:
    """A queue of expected result sets. Unexpected per-item reads fail immediately."""

    def __init__(self, *rows):
        self.rows = iter(rows)
        self.sql = []

    def get(self, model, key):
        assert model is User and key == USER.userId
        return User(id=key, baseCurrency="CNY", includeIndependentAssets=True)

    def execute(self, stmt):
        self.sql.append(str(stmt.compile(dialect=mysql.dialect())))
        return Result(next(self.rows))

    scalars = execute

    def flush(self):
        pass


def asset():
    return Position(
        id=str(uuid4()),
        userId=USER.userId,
        kind="account",
        side="asset",
        included=True,
        currency="CNY",
        name="工资卡",
        category="bank",
    )


def revision(p, amount, reason="balance", date=MIDNIGHT):
    return Revision(
        id=str(uuid4()),
        positionId=p.id,
        amount=Decimal(amount),
        reason=reason,
        sequence=1,
        effectiveDate=date,
        notes="",
    )


def test_history_badges_share_the_last_balance_read_and_business_day(monkeypatch):
    monkeypatch.setattr(portfolio, "today", lambda: DAY)
    first, second, third = asset(), asset(), asset()
    session = Reads(
        [first, second, third],
        [
            revision(first, "0.00000001"),
            revision(second, "4", date=datetime(2026, 1, 31, 15, 59)),
        ],
        [],
    )
    rows = portfolio.list_positions(session, USER)
    assert [p["activityDate"] for p in rows] == [DAY, None, None]
    assert [p["amount"] for p in rows] == ["1e-8", "4", "0"]
    assert all(p["outgoing"] == [] and "userId" not in p for p in rows)
    assert len(session.sql) == 3
    assert "PositionLink" in session.sql[-1] and "hidden" in session.sql[-1]


def test_summary_and_trend_reads_skip_links():
    p = asset()
    session = Reads([p], [revision(p, "9")])
    [item] = queries.current_positions(session, USER)
    assert "outgoing" not in item and item["revisions"][0]["amount"] == Decimal("9")
    assert len(session.sql) == 2
    session = Reads([p], [], [revision(p, "10")])
    queries.current_positions(
        session, USER, all_history=True, start=DAY, end=DAY, daily_only=True
    )
    assert len(session.sql) == 3
    assert all("PositionLink" not in sql for sql in session.sql)


def test_agent_update_does_not_invent_changes_to_notes_or_visibility():
    data = {"name": "新名称", "category": "bank"}
    params = dict(
        id=str(uuid4()), data=data, idempotencyKey=str(uuid4()), expectedState="0" * 64
    )
    assert agent_tools.validate("position_update", params)["data"] == data
    values = dict(data, archived=False, hidden=False, notes="")
    assert (
        agent_tools.validate("position_update", dict(params, data=values))["data"]
        == values
    )


def test_agent_snapshot_has_stable_bytes_and_constant_query_count():
    first, second = sorted([asset(), asset()], key=lambda p: p.id)
    link = PositionLink(id=str(uuid4()), sourceId=second.id, targetId=first.id)
    rev = revision(second, "6")
    session = Reads([first, second], [rev], [link], [], [], [], [], [])
    expected = [
        {**row(first), "revisions": [], "outgoing": []},
        {**row(second), "revisions": [row(rev)], "outgoing": [row(link)]},
    ]
    u = session.get(User, USER.userId)
    profile = {
        k: getattr(u, k)
        for k in (
            "username",
            "baseCurrency",
            "hiddenMenus",
            "showNotes",
            "idleMinutes",
            "accountGroupOrder",
            "sessionHours",
            "requireHiddenPassword",
            "overviewCards",
            "includeIndependentAssets",
        )
    }
    before = digest(agent_operations.stable([profile, expected, [], [], [], [], []]))
    assert agent_operations.state(session, USER.userId) == before
    assert len(session.sql) == 8
    for stmt in session.sql[1:3]:
        assert "JOIN" in stmt and "userId" in stmt and "ORDER BY" in stmt
    assert "`Icon`.data" not in session.sql[-1]


def test_replay_preserves_scheduled_deltas_without_fetching_each_peer():
    p = asset()
    anchor = revision(p, "50")
    expense = revision(p, "48", "scheduled_expense")
    payment = revision(p, "38", "loan_repay")
    t = Transfer(
        operation="repay",
        sourceId=p.id,
        targetId=str(uuid4()),
        sourceRevisionId=payment.id,
        targetRevisionId=str(uuid4()),
        amount="10",
        received="10",
        fee="-0.00000001",
    )
    records = [anchor, expense, payment]
    session = Reads([p], records, [(t, "asset", "liability")], records)
    replay = transfers.capture_replay(session, USER, [p.id])
    anchor.amount = Decimal("60")
    replay()
    assert expense.amount == Decimal("58")
    assert payment.amount == Decimal("48.00000001")
    assert len(session.sql) == 4 and session.sql[2].count("JOIN") == 2


def test_replay_rejects_a_missing_counterpart():
    p = asset()
    unpaired = revision(p, "100", "transfer_in")
    session = Reads([p], [unpaired], [], [unpaired])
    with pytest.raises(HTTPException) as exc:
        transfers.capture_replay(session, USER, [p.id])()
    assert exc.value.status_code == 409


class MovementSession(Reads):
    def __init__(self, *rows):
        super().__init__(*rows)
        self.writes = []

    def scalar(self, stmt):
        return self.execute(stmt).one_or_none()

    def add(self, instance):
        instance.id = instance.id or str(uuid4())
        self.writes.append(instance)

    def add_all(self, instances):
        for instance in instances:
            self.add(instance)


def repayment(payer, card):
    return dict(
        operation="repay",
        requestId=str(uuid4()),
        sourceId=payer.id,
        targetId=card.id,
        amount="30",
        received="30",
        date=DAY,
        fee="-0.00000001",
        notes="还款",
    )


def test_repayment_keeps_lock_order_independent_of_the_direction_of_payment():
    payer, card = asset(), asset()
    card.side = "liability"
    data = repayment(payer, card)
    session = MovementSession(
        [card, payer], [], [revision(card, "40"), revision(payer, "100")]
    )
    assert transfers.execute(session, USER, data) == {"id": data["requestId"]}
    assert len(session.sql) == 3
    assert "ORDER BY" in session.sql[0] and "FOR UPDATE" in session.sql[0]
    assert "UNION ALL" in session.sql[-1]
    assert session.sql[-1].count("LIMIT") == 2
    debit, credit, movement = session.writes
    assert debit.positionId == payer.id and debit.amount == Decimal("70.00000001")
    assert credit.positionId == card.id and credit.amount == Decimal("10")
    assert (movement.sourceRevisionId, movement.targetRevisionId) == (
        debit.id,
        credit.id,
    )


@pytest.mark.parametrize("unavailable", ["hidden", "archived", "missing"])
def test_unavailable_accounts_reject_new_movements_but_preserve_idempotent_results(
    unavailable,
):
    payer, card = asset(), asset()
    card.side = "liability"
    locked = [payer]
    if unavailable != "missing":
        setattr(card, unavailable, True)
        locked.append(card)
    data = repayment(payer, card)
    new = MovementSession(locked, [])
    with pytest.raises(HTTPException) as invalid:
        transfers.execute(new, USER, data)
    assert invalid.value.status_code == 400 and not new.writes

    old = Transfer(
        id=data["requestId"],
        effectiveDate=MIDNIGHT,
        **{k: v for k, v in data.items() if k not in {"requestId", "date"}},
    )
    retry = MovementSession(locked, [old])
    assert transfers.execute(retry, USER, data) == {"id": old.id}
    assert not retry.writes
    conflict = MovementSession(locked, [old])
    with pytest.raises(HTTPException) as changed:
        transfers.execute(conflict, USER, {**data, "notes": "另一笔"})
    assert changed.value.status_code == 409 and not conflict.writes


def test_archived_movement_edit_stops_after_one_visible_pair_read():
    payer, card = asset(), asset()
    card.archived = True
    movement = Transfer(id=str(uuid4()), sourceId=payer.id, targetId=card.id)
    session = MovementSession([(movement, payer, card)])
    with pytest.raises(HTTPException) as blocked:
        transfers.change(session, USER, movement.id)
    assert blocked.value.status_code == 409
    assert len(session.sql) == 1 and not session.writes

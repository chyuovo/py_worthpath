"""Scheduling contracts shared by edits, imports and on-demand processing."""

from contextlib import nullcontext
from datetime import datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import mysql
from sqlalchemy.exc import OperationalError

from app import queries, schedules
from app.models import Schedule
from app.schemas import ScheduleInput

OWNER = SimpleNamespace(userId=str(uuid4()), revealed=False)
START = datetime(2025, 10, 15, 8)
SOURCE = str(uuid4())
TARGET = str(uuid4())


def plan(**changes):
    return {
        "name": "  日常支出  ",
        "operation": "expense",
        "sourceId": SOURCE,
        "amount": "0.00000001",
        "nextAt": "2025-10-15T16:00",
        "intervalDays": 30,
        **changes,
    }


@pytest.mark.parametrize("bad", [1.5, True, None, -1, 3651, "1.5"])
def test_interval_does_not_truncate_or_accept_booleans(bad):
    with pytest.raises(ValueError):
        ScheduleInput.parse(plan(intervalDays=bad))


def test_schedule_contract_preserves_precision_and_rejects_invalid_pairs():
    assert ScheduleInput.parse(plan(intervalDays="0")) == {
        **plan(name="日常支出", intervalDays=0),
        "targetId": None,
        "notes": "",
        "received": "0",
    }
    for change in (
        {"sourceId": []},
        {"targetId": TARGET},
        {"amount": "0"},
        {"nextAt": "2025-10-15"},
        {"operation": "transfer", "targetId": SOURCE, "received": "1"},
        {"operation": "transfer", "targetId": TARGET, "received": "0"},
    ):
        with pytest.raises(ValueError):
            ScheduleInput.parse(plan(**change))


@pytest.mark.parametrize(
    "changes",
    [{"kind": "debt"}, {"archived": True}, {"hidden": True}, {"side": "liability"}],
)
def test_expense_requires_an_active_visible_asset_account(monkeypatch, changes):
    account = SimpleNamespace(
        kind="account", side="asset", hidden=False, archived=False
    )
    monkeypatch.setattr(queries, "lock_positions", lambda s, r, ids: [account])
    values = ScheduleInput.parse(plan())
    schedules.validate_accounts(None, OWNER, values)
    vars(account).update(changes)
    with pytest.raises(HTTPException) as exc:
        schedules.validate_accounts(None, OWNER, values)
    assert exc.value.status_code == 400


def test_transfer_checks_visibility_and_currency_on_the_locked_pair(monkeypatch):
    source = SimpleNamespace(
        kind="account", hidden=False, archived=False, currency="CNY"
    )
    target = SimpleNamespace(
        kind="account", hidden=True, archived=False, currency="USD"
    )
    values = ScheduleInput.parse(
        plan(operation="transfer", targetId=TARGET, received="1")
    )
    revealed = SimpleNamespace(userId=OWNER.userId, revealed=True)

    def locked(s, r, ids):
        assert ids == [SOURCE, TARGET]
        return [target, source]

    monkeypatch.setattr(queries, "lock_positions", locked)
    with pytest.raises(HTTPException) as hidden:
        schedules.validate_accounts(None, OWNER, values)
    assert hidden.value.status_code == 400
    schedules.validate_accounts(None, revealed, values)
    target.currency = "CNY"
    with pytest.raises(HTTPException) as mismatch:
        schedules.validate_accounts(None, revealed, values)
    assert "同币种" in mismatch.value.detail
    schedules.validate_accounts(
        None, revealed, {**values, "received": values["amount"]}
    )


def batch(count):
    due = [
        SimpleNamespace(
            id=str(uuid4()),
            **plan(
                operation="transfer",
                targetId=TARGET,
                notes="",
                nextAt=START,
                intervalDays=0,
                received="0.00000001",
            ),
        )
        for _ in range(count)
    ]
    pending = iter(due)

    def candidates(stmt):
        sql = stmt.compile(
            dialect=mysql.dialect(), compile_kwargs={"literal_binds": True}
        )
        assert str(sql).endswith("LIMIT 21")
        return SimpleNamespace(all=lambda: [entry.id for entry in due])

    session = SimpleNamespace(
        scalars=candidates,
        scalar=lambda stmt: next(pending),
        begin_nested=nullcontext,
        flush=lambda: None,
    )
    return session


def test_database_failures_escape_to_the_transaction_retry_boundary(monkeypatch):
    def deadlock(s, r, data):
        raise OperationalError("fixture", {}, Exception(1213, "deadlock"))

    monkeypatch.setattr(schedules, "execute", deadlock)
    with pytest.raises(OperationalError):
        schedules.run(batch(1), OWNER)


def test_invalid_account_skips_only_its_own_plan_unless_the_batch_is_atomic(
    monkeypatch,
):
    def first_invalid():
        pending = [HTTPException(400, "无效的计划账户")]

        def attempt(s, r, data):
            if pending:
                raise pending.pop()

        return attempt

    monkeypatch.setattr(schedules, "execute", first_invalid())
    result = schedules.run(batch(2), OWNER)
    assert result["executed"] == 1
    assert (
        len(result["errors"]) == 1
        and result["errors"][0]["message"] == "无效的计划账户"
    )

    monkeypatch.setattr(schedules, "execute", first_invalid())
    with pytest.raises(HTTPException):
        schedules.run(batch(2), OWNER, atomic_batch=True)


@pytest.mark.parametrize("count,more", [(19, False), (20, False), (21, True)])
def test_batch_distinguishes_a_full_last_page_from_pending_work(
    monkeypatch, count, more
):
    session = batch(count)
    executed = []
    monkeypatch.setattr(schedules, "execute", lambda s, r, data: executed.append(data))
    result = schedules.run(session, OWNER)
    assert result == {"executed": min(count, 20), "errors": [], "hasMore": more}
    assert (
        len(executed) == len({item["requestId"] for item in executed}) == min(count, 20)
    )


def test_schedule_list_returns_both_accounts_and_currencies_in_one_query():
    p = Schedule(
        id=str(uuid4()),
        userId=OWNER.userId,
        **plan(nextAt=START, operation="transfer", targetId=TARGET, received="0.08"),
    )
    statements = []

    def execute(stmt):
        statements.append(str(stmt.compile(dialect=mysql.dialect())))
        return [(p, "工资卡", "CNY", "旅行账户", "USD")]

    rows = schedules.list_plans(SimpleNamespace(execute=execute), OWNER)
    assert len(statements) == 1
    assert "hidden" in statements[0] and "userId" in statements[0]
    assert rows[0]["sourceName"] == "工资卡" and rows[0]["targetName"] == "旅行账户"
    assert rows[0]["sourceCurrency"] == "CNY" and rows[0]["targetCurrency"] == "USD"
    assert rows[0]["nextAt"] == "2025-10-15T16:00"
    assert "userId" not in rows[0]


@pytest.mark.parametrize("interval,more", [(0, False), (7, True), (30, False)])
def test_expense_records_exact_balance_and_advances_from_original_due_date(
    monkeypatch, interval, more
):
    current = START + timedelta(days=8)
    due = SimpleNamespace(
        id=str(uuid4()),
        enabled=True,
        completed=False,
        **plan(nextAt=START, notes="月供", intervalDays=interval),
    )
    account = SimpleNamespace(id=SOURCE, kind="account", side="asset", archived=False)
    monkeypatch.setattr(schedules, "now", lambda: current)
    monkeypatch.setattr(schedules, "own", lambda *args: account)
    monkeypatch.setattr(
        schedules, "latest", lambda *args: SimpleNamespace(amount="123.45")
    )
    entries = []
    session = SimpleNamespace(
        scalars=lambda stmt: SimpleNamespace(all=lambda: [due.id]),
        scalar=lambda stmt: due,
        add=entries.append,
        begin_nested=nullcontext,
        flush=lambda: None,
    )
    assert schedules.run(session, OWNER) == {
        "executed": 1,
        "errors": [],
        "hasMore": more,
    }
    (entry,) = entries
    assert entry.amount == Decimal("123.44999999")
    assert entry.effectiveDate == current and entry.reason == "scheduled_expense"
    assert entry.id == schedules.occurrence_id(due.id, START)
    assert entry.notes.endswith("2025-10-15T16:00\n月供")
    assert due.nextAt == START + timedelta(days=interval)
    assert due.completed == (interval == 0) and due.enabled == (interval != 0)

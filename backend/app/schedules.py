# 定时计划：由页面按需执行，单批最多 20 项；不进行真实资金划转。
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import aliased

from .common import (
    business_date,
    business_time,
    dec,
    digest,
    fail,
    fixed,
    iso,
    now,
    row,
)
from .models import Position, Revision, Schedule
from .queries import latest, lock_active_positions, own, positions_query
from .schemas import ScheduleInput
from .transfers import execute

BATCH_SIZE = 20


def _visible(r):
    ids = (
        positions_query(r)
        .where(Position.kind == "account")
        .with_only_columns(Position.id)
    )
    return select(Schedule).where(
        Schedule.userId == r.userId,
        Schedule.sourceId.in_(ids),
        or_(Schedule.targetId.is_(None), Schedule.targetId.in_(ids)),
    )


def validate_accounts(s, r, v):
    ids = [v["sourceId"]] + ([v["targetId"]] if v["targetId"] else [])
    ps = [p for p in lock_active_positions(s, r, ids) if p.kind == "account"]
    if len(ps) != len(ids) or (
        v["operation"] == "expense" and any(p.side != "asset" for p in ps)
    ):
        fail("请选择启用的账户（支出计划使用资产账户）")
    if (
        v["operation"] == "transfer"
        and ps[0].currency == ps[1].currency
        and dec(v["amount"]) != dec(v["received"])
    ):
        fail("同币种转出与到账金额必须一致")


def occurrence_id(id, when):
    h = digest(id + ":" + iso(when))
    return h[:8] + "-" + h[8:12] + "-4" + h[13:16] + "-a" + h[17:20] + "-" + h[20:32]


def _expense(s, r, plan, occurrence, day, memo):
    account = own(s, r, plan.sourceId, True)
    if account.kind != "account" or account.side != "asset" or account.archived:
        fail("计划账户已归档或不可用")
    previous = latest(s, account.id)
    after = dec(previous.amount if previous else 0) - dec(plan.amount)
    if abs(after) >= dec("10000000000000000"):
        fail("变更后的金额超出支持范围")
    s.add(
        Revision(
            id=occurrence,
            positionId=account.id,
            amount=after,
            effectiveDate=business_date(day),
            notes=memo,
            reason="scheduled_expense",
        )
    )


def _apply_occurrence(s, r, plan, current):
    scheduled = plan.nextAt
    occurrence = occurrence_id(plan.id, scheduled)
    day = business_time(current)
    memo = f"计划：{plan.name} · 应执行时间 {business_time(scheduled)}\n{plan.notes}"[
        :2000
    ]
    if plan.operation == "transfer":
        execute(
            s,
            r,
            dict(
                sourceId=plan.sourceId,
                targetId=plan.targetId,
                amount=fixed(plan.amount),
                received=fixed(plan.received),
                fee="0",
                date=day,
                notes=memo,
                requestId=occurrence,
            ),
        )
    else:
        _expense(s, r, plan, occurrence, day, memo)
    if plan.intervalDays:
        plan.nextAt = scheduled + timedelta(days=plan.intervalDays)
    else:
        plan.enabled = False
        plan.completed = True


def run(s, r, atomic_batch=False):
    current = now()
    due = _visible(r).where(Schedule.enabled.is_(True), Schedule.nextAt <= current)
    # Fetch just keys so the locking read below owns the current plan state.
    ids = s.scalars(
        due.with_only_columns(Schedule.id)
        .order_by(Schedule.nextAt, Schedule.id)
        .limit(BATCH_SIZE + 1)
    ).all()
    executed = 0
    errors = []
    has_more = len(ids) > BATCH_SIZE
    for plan_id in ids[:BATCH_SIZE]:
        try:
            with s.begin_nested():
                plan = s.scalar(due.where(Schedule.id == plan_id).with_for_update())
                if not plan:
                    continue
                _apply_occurrence(s, r, plan, current)
                still_due = bool(plan.intervalDays) and plan.nextAt <= current
                s.flush()
        except (HTTPException, ValueError) as error:
            # Database errors must reach the outer transaction retry boundary.
            if atomic_batch or (
                isinstance(error, HTTPException) and error.status_code >= 500
            ):
                raise
            errors.append(
                {
                    "id": plan_id,
                    "message": error.detail
                    if isinstance(error, HTTPException) and error.status_code == 400
                    else "计划未执行，请刷新或检查账户状态后重试",
                }
            )
        else:
            executed += 1
            has_more |= still_due
    return {"executed": executed, "errors": errors, "hasMore": has_more}


def list_plans(s, r):
    source, target = aliased(Position), aliased(Position)
    stmt = (
        _visible(r)
        .add_columns(source.name, source.currency, target.name, target.currency)
        .join(source, source.id == Schedule.sourceId)
        .outerjoin(target, target.id == Schedule.targetId)
        .order_by(Schedule.nextAt, Schedule.id)
    )
    return [
        {
            **{k: v for k, v in row(plan).items() if k != "userId"},
            "nextAt": business_time(plan.nextAt),
            "sourceName": source_name,
            "sourceCurrency": source_ccy,
            "targetName": target_name,
            "targetCurrency": target_ccy,
        }
        for plan, source_name, source_ccy, target_name, target_ccy in s.execute(stmt)
    ]


def _validated_values(s, r, body):
    values = ScheduleInput.parse(body)
    validate_accounts(s, r, values)
    values["nextAt"] = business_date(values["nextAt"])
    return values


def create(s, r, body):
    plan = Schedule(userId=r.userId, **_validated_values(s, r, body))
    s.add(plan)
    s.flush()
    return {"id": plan.id}


def _locked_plan(s, r, plan_id):
    plan = s.scalar(_visible(r).where(Schedule.id == plan_id).with_for_update())
    if not plan:
        fail("计划不存在", 404)
    return plan


def remove(s, r, plan_id):
    s.delete(_locked_plan(s, r, plan_id))
    return {"ok": True}


def toggle(s, r, plan_id, body):
    plan = _locked_plan(s, r, plan_id)
    if (
        not isinstance(body, dict)
        or set(body) != {"enabled"}
        or type(body["enabled"]) is not bool
    ):
        fail("计划参数无效")
    if plan.completed and body["enabled"]:
        fail("一次性计划已完成，请新建计划")
    plan.enabled = body["enabled"]
    return {"ok": True}


def replace(s, r, plan_id, body):
    plan = _locked_plan(s, r, plan_id)
    if plan.completed:
        fail("一次性计划已完成，请新建计划")
    for key, value in _validated_values(s, r, body).items():
        setattr(plan, key, value)
    return {"ok": True}

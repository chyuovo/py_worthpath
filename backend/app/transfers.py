# 配对记账：双边余额与历史共用事务；修改或撤销后重算后续配对记录。
"""Shared, transactional paired movements and historical replay."""

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Load, aliased

from .calculation import movement_deltas
from .common import PAIRED, business_date, business_time, dec, fail, one, row
from .models import Position, PositionLink, Revision, Transfer
from .pagination import LedgerPage
from .queries import latest_many, lock_active_positions, lock_positions, position_scope
from .schemas import TransferInput


def _same_request(old, data, when):
    return (
        old.effectiveDate == when
        and all(
            getattr(old, k) == data[k]
            for k in ("sourceId", "targetId", "operation", "notes")
        )
        and all(
            dec(getattr(old, k)) == dec(data[k]) for k in ("amount", "received", "fee")
        )
    )


def _valid_pair(source, target, operation):
    if source.kind != "account":
        return False
    if operation == "transfer":
        return target.kind == "account"
    if source.side != "asset":
        return False
    if target.kind == "account":
        return operation == "repay" and target.side == "liability"
    side = "liability" if operation in ("borrow", "repay") else "asset"
    return target.kind == "debt" and target.side == side


def execute(s, r, body):
    v = TransferInput.parse(body)
    when = business_date(v["date"])
    # 固定锁顺序后再读取余额和幂等记录，防止并发双重记账及交叉死锁。
    ids = [v["sourceId"], v["targetId"]]
    accounts = {p.id: p for p in lock_active_positions(s, r, ids)}
    # An identical retry must still succeed after an account has been archived.
    if v["requestId"]:
        old = one(s, Transfer, id=v["requestId"], userId=r.userId)
        if old:
            if not _same_request(old, v, when):
                fail("转账请求标识已使用，请刷新后重试", 409)
            return {"id": old.id}
    if len(accounts) != 2 or any(key not in accounts for key in ids):
        fail("只能在自己的启用账户之间转账（隐藏账户须先解锁）")
    source, target = (accounts[key] for key in ids)
    op = v["operation"]
    if not _valid_pair(source, target, op):
        fail("请选择资产账户及对应债务；还款也可选择负债账户")
    prev = {rev.positionId: rev for rev in latest_many(s, ids)}
    if any(rev.effectiveDate > when for rev in prev.values()):
        fail("转账时间不能早于任一账户的最新余额记录，请以当前余额转账", 409)
    if source.currency == target.currency and dec(v["amount"]) != dec(v["received"]):
        fail("同币种转出与到账金额必须一致，手续费单独填写")
    sd, td, sreason, treason = movement_deltas(
        op, v["amount"], v["received"], v["fee"], source.side, target.side
    )
    after_source = dec(prev[source.id].amount if source.id in prev else 0) + sd
    after_target = dec(prev[target.id].amount if target.id in prev else 0) + td
    if target.kind == "debt" and after_target < 0:
        fail("收款或还款不能超过剩余债务")
    if max(abs(after_source), abs(after_target)) >= dec("10000000000000000"):
        fail("变更后的金额超出支持范围")
    outgoing = Revision(
        positionId=source.id,
        amount=after_source,
        effectiveDate=when,
        notes=v["notes"],
        reason=sreason,
    )
    incoming = Revision(
        positionId=target.id,
        amount=after_target,
        effectiveDate=when,
        notes=v["notes"],
        reason=treason,
    )
    s.add_all([outgoing, incoming])
    s.flush()
    t = Transfer(
        userId=r.userId,
        operation=op,
        sourceId=source.id,
        targetId=target.id,
        sourceRevisionId=outgoing.id,
        targetRevisionId=incoming.id,
        sourceCurrency=source.currency,
        targetCurrency=target.currency,
        amount=v["amount"],
        received=v["received"],
        fee=v["fee"],
        effectiveDate=when,
        notes=v["notes"],
    )
    if v["requestId"]:
        t.id = v["requestId"]
    s.add(t)
    s.flush()
    if (
        op != "transfer"
        and target.kind == "debt"
        and not one(s, PositionLink, sourceId=target.id, targetId=source.id)
    ):
        s.add(PositionLink(sourceId=target.id, targetId=source.id))
    return {"id": t.id}


# 绝对余额作为锚点；转账和计划支出保留原增量，按业务时间与自增顺序回放。
def capture_replay(s, r, ids):
    kinds = {p.id: p.kind for p in lock_positions(s, r, ids)}
    if set(kinds) != set(ids):
        fail("项目不存在", 404)
    records = s.scalars(
        select(Revision)
        .where(Revision.positionId.in_(ids))
        .order_by(Revision.effectiveDate, Revision.sequence)
    ).all()
    deltas = {}
    balances = {}
    for rev in records:
        if rev.reason == "scheduled_expense":
            deltas[rev.id] = dec(rev.amount) - balances.get(rev.positionId, dec(0))
        balances[rev.positionId] = dec(rev.amount)

    def replay():
        s.flush()
        # Even when a peer is hidden, its side is required to replay the
        # visible position correctly. Do not load any other peer data.
        source = aliased(Position)
        target = aliased(Position)
        pairs = (
            select(Transfer, source.side, target.side)
            .join(source, source.id == Transfer.sourceId)
            .join(target, target.id == Transfer.targetId)
            .where(
                Transfer.userId == r.userId,
                source.userId == r.userId,
                target.userId == r.userId,
                or_(Transfer.sourceId.in_(ids), Transfer.targetId.in_(ids)),
            )
        )
        for t, source_side, target_side in s.execute(pairs):
            sd, td, _, _ = movement_deltas(
                t.operation, t.amount, t.received, t.fee, source_side, target_side
            )
            deltas[t.sourceRevisionId] = sd
            deltas[t.targetRevisionId] = td
        current = s.scalars(
            select(Revision)
            .where(Revision.positionId.in_(ids))
            .order_by(Revision.effectiveDate, Revision.sequence)
        ).all()
        balances.clear()
        for rev in current:
            delta = (
                deltas.get(rev.id)
                if rev.reason in PAIRED + ["scheduled_expense"]
                else None
            )
            if rev.reason in PAIRED and delta is None:
                fail("配对记录不完整，无法重算", 409)
            amount = (
                balances.get(rev.positionId, dec(0)) + delta
                if delta is not None
                else dec(rev.amount)
            )
            if amount < 0 and kinds[rev.positionId] != "account":
                fail("修改后债务或资产金额不能为负数")
            if abs(amount) >= dec("10000000000000000"):
                fail("重算后的金额超出支持范围")
            balances[rev.positionId] = amount
            rev.amount = amount
        s.flush()

    return replay


def visible_transfer(r, *, id=None, revision_id=None):
    source = aliased(Position, name="source_account")
    target = aliased(Position, name="target_account")
    stmt = (
        select(Transfer, source, target)
        .join(source, source.id == Transfer.sourceId)
        .join(target, target.id == Transfer.targetId)
        .where(
            Transfer.userId == r.userId,
            position_scope(r, source),
            position_scope(r, target),
        )
        .options(
            Load(source).load_only(
                source.name, source.kind, source.currency, source.archived
            ),
            Load(target).load_only(
                target.name, target.kind, target.currency, target.archived
            ),
        )
    )
    if id:
        stmt = stmt.where(Transfer.id == id)
    if revision_id:
        stmt = stmt.where(
            or_(
                Transfer.sourceRevisionId == revision_id,
                Transfer.targetRevisionId == revision_id,
            )
        )
    return stmt


def describe(transfer, source, target):
    value = row(transfer)
    value.pop("userId")
    value.pop("importedFromId")
    value["date"] = business_time(value.pop("effectiveDate"))
    value["source"] = {"name": source.name, "kind": source.kind}
    value["target"] = {"name": target.name, "kind": target.kind}
    return value


def by_revision(s, r, revision_id):
    entry = s.execute(visible_transfer(r, revision_id=revision_id)).one_or_none()
    if not entry:
        fail("资金往来记录不存在", 404)
    return describe(*entry)


def list_transfers(s, r, query):
    page = LedgerPage.parse(query)
    stmt = visible_transfer(r)
    if page.position_id:
        stmt = stmt.where(
            or_(
                Transfer.sourceId == page.position_id,
                Transfer.targetId == page.position_id,
            )
        )
    return page.fetch(s, stmt, Transfer.id, describe, r.revealed)


def change(s, r, id, body=None):
    movement = s.execute(visible_transfer(r, id=id)).one_or_none()
    if not movement:
        fail("资金往来记录不存在", 404)
    t, source, target = movement
    if source.archived or target.archived:
        fail("请先恢复归档项目", 409)
    replay = capture_replay(s, r, [source.id, target.id])
    if body is not None:
        v = TransferInput.parse(body)
        if any(v[k] != getattr(t, k) for k in ("sourceId", "targetId", "operation")):
            fail("修改记录不能更换账户或操作类型，请删除后重新创建")
        if t.sourceCurrency == t.targetCurrency and dec(v["amount"]) != dec(
            v["received"]
        ):
            fail("同币种转出与到账金额必须一致，手续费单独填写")
        for k in ("amount", "received", "fee", "notes"):
            setattr(t, k, v[k])
        t.effectiveDate = business_date(v["date"])
        for rid in (t.sourceRevisionId, t.targetRevisionId):
            rev = s.get(Revision, rid)
            rev.effectiveDate = t.effectiveDate
            rev.notes = t.notes
    else:
        ids = [t.sourceRevisionId, t.targetRevisionId]
        s.delete(t)
        s.flush()
        s.execute(delete(Revision).where(Revision.id.in_(ids)))
    replay()
    return {"ok": True}

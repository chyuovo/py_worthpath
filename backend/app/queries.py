# 查询与分页：先按用户和隐藏权限过滤，再读取余额历史；游标保留业务时间及顺序。
from datetime import date, timedelta

from sqlalchemy import and_, func, or_, select, text, union_all
from sqlalchemy.orm import Load, aliased

from .calculation import history_row
from .common import business_date, decimal_string, fail, row, today
from .models import ExchangeRate, Position, PositionLink, Revision
from .pagination import LedgerPage


def position_scope(r, model=Position):
    owner = model.userId == r.userId
    return owner if r.revealed else and_(owner, model.hidden.is_(False))


def positions_query(r):
    return select(Position).where(position_scope(r))


def own(s, r, id, lock=False):
    q = positions_query(r).where(Position.id == id)
    if lock:
        q = q.with_for_update()
    p = s.scalar(q)
    if not p:
        fail("项目不存在", 404)
    return p


def lock_positions(s, r, ids):
    # Transfer creation and replay must take the same locks in the same order.
    return s.scalars(
        select(Position)
        .where(Position.userId == r.userId, Position.id.in_(sorted(set(ids))))
        .order_by(Position.id)
        .with_for_update()
    ).all()


def lock_active_positions(s, r, ids):
    return [
        p
        for p in lock_positions(s, r, ids)
        if not p.archived and (r.revealed or not p.hidden)
    ]


def _latest_query(id, before):
    q = select(Revision).where(Revision.positionId == id)
    if before:
        q = q.where(Revision.effectiveDate < before)
    return q.order_by(Revision.effectiveDate.desc(), Revision.sequence.desc()).limit(1)


def latest(s, id, before=None):
    return s.scalar(_latest_query(id, before))


# 每个项目只走索引读取一条最新记录，避免 ORM 对多项目逐个查询或扫描全部历史。
def latest_many(s, ids, before=None):
    output = []
    for offset in range(0, len(ids), 100):
        branches = [_latest_query(id, before) for id in ids[offset : offset + 100]]
        if branches:
            output.extend(
                s.scalars(select(Revision).from_statement(union_all(*branches))).all()
            )
    return output


def current_positions(
    s,
    r,
    kind=None,
    *,
    id=None,
    all_history=False,
    start=None,
    end=None,
    daily_only=False,
    as_of=None,
    include_links=False,
):
    """Read a snapshot or a time range, always scoped to the caller's positions.

    Only detail, list and backup need outgoing links. A bounded period also
    includes the balance immediately before its first business day.
    """
    q = positions_query(r)
    if kind:
        q = q.where(Position.kind == kind)
    if id:
        q = q.where(Position.id == id)
    ps = s.scalars(q.order_by(Position.createdAt.desc(), Position.id.desc())).all()
    ids = [p.id for p in ps]
    if not ids:
        return []
    grouped = {id: [] for id in ids}
    if all_history:
        rq = select(Revision).where(Revision.positionId.in_(ids))
        if start:
            rq = rq.where(Revision.effectiveDate >= business_date(start))
        if end:
            rq = rq.where(
                Revision.effectiveDate < business_date(end) + timedelta(days=1)
            )
        if daily_only:
            # 趋势仅需要北京时间每日最后余额；同日记录由业务时间和自增顺序共同排序。
            ranked = rq.add_columns(
                func.row_number()
                .over(
                    partition_by=[
                        Revision.positionId,
                        func.date(Revision.effectiveDate + text("INTERVAL 8 HOUR")),
                    ],
                    order_by=[Revision.effectiveDate.desc(), Revision.sequence.desc()],
                )
                .label("_rank")
            ).subquery()
            rq = select(aliased(Revision, ranked)).where(ranked.c._rank == 1)
        rows = list(s.scalars(rq))
        if start:
            rows = latest_many(s, ids, business_date(start)) + rows
        rows.sort(key=lambda v: (v.effectiveDate, v.sequence))
    else:
        rows = latest_many(s, ids, business_date(as_of or today()) + timedelta(days=1))
    for rev in rows:
        grouped[rev.positionId].append(row(rev))
    result = [{**row(p), "revisions": grouped[p.id]} for p in ps]
    if include_links:
        outgoing = _outgoing(s, r, ids)
        for p in result:
            p["outgoing"] = outgoing[p["id"]]
    return result


def _outgoing(s, r, ids):
    links_query = (
        select(PositionLink, Position.name, Position.kind)
        .join(Position, Position.id == PositionLink.targetId)
        .where(PositionLink.sourceId.in_(ids), position_scope(r))
    )
    outgoing = {id: [] for id in ids}
    for link, name, kind in s.execute(links_query):
        outgoing[link.sourceId].append(
            {**row(link), "target": {"name": name, "kind": kind}}
        )
    return outgoing


def current_rates(s, r, currencies, base, day):
    branches = [
        select(ExchangeRate)
        .where(
            ExchangeRate.userId == r.userId,
            ExchangeRate.currency == currency,
            ExchangeRate.baseCurrency == base,
            ExchangeRate.date <= date.fromisoformat(day),
        )
        .order_by(ExchangeRate.date.desc())
        .limit(1)
        for currency in sorted(set(currencies) - {base})
    ]
    return (
        [
            row(v)
            for v in s.scalars(
                select(ExchangeRate).from_statement(union_all(*branches))
            )
        ]
        if branches
        else []
    )


def rate_history(s, r, currencies, base, start, end):
    prior = (date.fromisoformat(start) - timedelta(days=1)).isoformat()
    rows = [
        row(v)
        for v in s.scalars(
            select(ExchangeRate).where(
                ExchangeRate.userId == r.userId,
                ExchangeRate.currency.in_(set(currencies)),
                ExchangeRate.baseCurrency == base,
                ExchangeRate.date >= date.fromisoformat(start),
                ExchangeRate.date <= date.fromisoformat(end),
            )
        )
    ]
    return current_rates(s, r, currencies, base, prior) + rows


def rates(s, r):
    return [
        row(x)
        for x in s.scalars(
            select(ExchangeRate).where(ExchangeRate.userId == r.userId)
        ).all()
    ]


def _history_item(revision, position, before):
    # Preserve the public decimal serialization of the previous balance.
    item = history_row(
        {
            "id": position.id,
            "name": position.name,
            "kind": position.kind,
            "side": position.side,
            "currency": position.currency,
        },
        row(revision),
        before if before is not None else 0,
    )
    item["before"] = decimal_string(before) if before is not None else "0"
    return item


def history(s, r, query):
    page = LedgerPage.parse(query)
    prior = aliased(Revision)
    # The predecessor may be outside the page or date filter. Use the existing
    # (positionId, effectiveDate, sequence) index without extra round trips.
    previous_amount = (
        select(prior.amount)
        .where(
            prior.positionId == Revision.positionId,
            or_(
                prior.effectiveDate < Revision.effectiveDate,
                and_(
                    prior.effectiveDate == Revision.effectiveDate,
                    prior.sequence < Revision.sequence,
                ),
            ),
        )
        .order_by(prior.effectiveDate.desc(), prior.sequence.desc())
        .limit(1)
        .correlate(Revision)
        .scalar_subquery()
    )
    stmt = (
        select(Revision, Position, previous_amount)
        .join(Position, Position.id == Revision.positionId)
        .where(position_scope(r))
        .options(
            Load(Position).load_only(
                Position.name, Position.kind, Position.side, Position.currency
            )
        )
    )
    if page.position_id:
        stmt = stmt.where(Revision.positionId == page.position_id)
    return page.fetch(s, stmt, Revision.sequence, _history_item, r.revealed)

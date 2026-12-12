"""Read an owned portfolio and generate a stable account-state fingerprint."""

import base64
import json

from sqlalchemy import or_, select

from ..auth import Context
from ..common import (
    DEFAULT_CARDS,
    business_time,
    decimal_string,
    digest,
    iso,
    now,
    row,
    serializable,
)
from ..models import Icon, MetalPrice, Schedule, Transfer, User
from ..queries import current_positions, rates


def data(s, user_id):
    r = Context(user_id, "", True)
    u = s.get(User, user_id)
    ps = current_positions(s, r, all_history=True, include_links=True)
    positions = []
    links = []
    for p in ps:
        p.pop("userId")
        links.extend(
            dict(sourceId=link["sourceId"], targetId=link["targetId"])
            for link in p.pop("outgoing")
        )
        p["revisions"] = [
            dict(
                id=v["id"],
                sequence=v["sequence"],
                amount=decimal_string(v["amount"]),
                date=business_time(v["effectiveDate"]),
                notes=v["notes"],
                reason=v["reason"],
                createdAt=iso(v["createdAt"]),
                updatedAt=iso(v["updatedAt"]),
            )
            for v in p["revisions"]
        ]
        positions.append(p)
    rs = [
        {k: v[k] for k in ("currency", "baseCurrency", "date", "rate", "source")}
        for v in rates(s, r)
    ]
    for v in rs:
        v["date"] = v["date"].isoformat()
    icon_ids = [p["iconId"] for p in ps if p["iconId"]]
    icons = [
        dict(
            id=i.id,
            name=i.name,
            shared=i.shared,
            hash=i.hash,
            image=base64.b64encode(i.data).decode(),
        )
        for i in s.scalars(
            select(Icon).where(or_(Icon.ownerId == user_id, Icon.id.in_(icon_ids)))
        )
    ]
    ts = []
    for t in s.scalars(select(Transfer).where(Transfer.userId == user_id)):
        v = row(t)
        v.pop("userId")
        v["date"] = business_time(v.pop("effectiveDate"))
        ts.append(v)
    plans = []
    for t in s.scalars(select(Schedule).where(Schedule.userId == user_id)):
        v = row(t)
        v.pop("userId")
        v["nextAt"] = business_time(v["nextAt"])
        plans.append(v)
    prices = []
    for t in s.scalars(select(MetalPrice).where(MetalPrice.userId == user_id)):
        v = row(t)
        v.pop("id")
        v.pop("userId")
        v["date"] = v["date"].isoformat()
        prices.append(v)
    preferences = {
        k: getattr(u, k)
        for k in (
            "showNotes",
            "idleMinutes",
            "sessionHours",
            "requireHiddenPassword",
            "includeIndependentAssets",
        )
    }
    preferences.update(
        hiddenMenus=list(filter(None, u.hiddenMenus.split(","))),
        accountGroupOrder=u.accountGroupOrder or [],
        overviewCards=u.overviewCards if u.overviewCards is not None else DEFAULT_CARDS,
    )
    currencies = list(
        dict.fromkeys(
            [u.baseCurrency]
            + [p["currency"] for p in ps]
            + [c for v in rs for c in (v["currency"], v["baseCurrency"])]
        )
    )
    return serializable(
        dict(
            format="worthpath",
            version=9,
            exportedAt=iso(now()),
            baseCurrency=u.baseCurrency,
            preferences=preferences,
            currencies=currencies,
            positions=positions,
            links=links,
            rates=rs,
            icons=icons,
            transfers=ts,
            schedules=plans,
            metalPrices=prices,
        )
    )


def fingerprint(b):
    b = json.loads(json.dumps(b))
    b.pop("exportedAt", None)
    b["positions"].sort(key=lambda p: p["id"])
    for p in b["positions"]:
        p["revisions"].sort(key=lambda v: v["id"])
    b["links"].sort(key=lambda v: v["sourceId"] + v["targetId"])
    b["rates"].sort(key=lambda v: v["currency"] + v["baseCurrency"] + v["date"])
    b["metalPrices"].sort(key=lambda v: v["metalType"] + v["currency"] + v["date"])
    b["currencies"].sort()
    for key in ("icons", "transfers", "schedules"):
        b[key].sort(key=lambda v: v["id"])
    return digest(json.dumps(b, ensure_ascii=False, separators=(",", ":")))

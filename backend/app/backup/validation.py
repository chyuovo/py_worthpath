"""Validate backup relationships, decimal precision and paired transaction semantics."""

import base64
import hashlib
import io
from uuid import UUID

from fastapi import HTTPException

from ..calculation import movement_deltas
from ..common import CURRENCIES, DEFAULT_CARDS, PAIRED, dec, fail
from ..icons import normalize
from ..models import Position
from ..schemas import (
    PositionInput,
    RevisionInput,
    ScheduleInput,
    TransferInput,
    check_date,
    money,
)


def _validate(b):
    required = {
        "format",
        "version",
        "exportedAt",
        "baseCurrency",
        "preferences",
        "currencies",
        "positions",
        "links",
        "rates",
        "icons",
        "transfers",
        "schedules",
        "metalPrices",
    }
    if (
        not isinstance(b, dict)
        or set(b) != required
        or b["format"] != "worthpath"
        or b["version"] != 9
    ):
        fail("备份数据必须来自当前 ZIP v9 格式")
    if (
        b["baseCurrency"] not in CURRENCIES
        or b["baseCurrency"] not in b["currencies"]
        or set(b["currencies"]) - set(CURRENCIES)
    ):
        fail("币种清单不完整")
    preferences = b["preferences"]
    preference_keys = {
        "hiddenMenus",
        "accountGroupOrder",
        "sessionHours",
        "requireHiddenPassword",
        "overviewCards",
        "includeIndependentAssets",
        "showNotes",
        "idleMinutes",
    }
    if not isinstance(preferences, dict) or set(preferences) != preference_keys:
        fail("备份个人设置字段不完整")
    for key in ("requireHiddenPassword", "includeIndependentAssets", "showNotes"):
        if type(preferences[key]) is not bool:
            fail("备份设置类型无效")
    for key, low, high in (("sessionHours", 1, 720), ("idleMinutes", 0, 1440)):
        if type(preferences[key]) is not int or not low <= preferences[key] <= high:
            fail("备份设置范围无效")
    for key, maximum, options in (
        (
            "hiddenMenus",
            7,
            [
                "overview",
                "account",
                "asset",
                "debt",
                "history",
                "calendar",
                "schedules",
            ],
        ),
        ("overviewCards", 7, DEFAULT_CARDS),
        ("accountGroupOrder", 1000, None),
    ):
        values = preferences[key]
        if (
            not isinstance(values, list)
            or any(not isinstance(x, str) for x in values)
            or len(values) > maximum
        ):
            fail("备份设置列表无效")
        if key == "accountGroupOrder":
            values = [x.strip() for x in values]
            if any(len(x) > 60 for x in values):
                fail("分组名称过长")
        if len(set(values)) != len(values) or (
            options is not None and set(values) - set(options)
        ):
            fail("备份设置列表无效")
    position_keys = set(Position.__table__.columns.keys()) - {"userId"}
    for position in b["positions"]:
        if set(position) - position_keys - {"revisions"} or (
            position_keys - {"lastRepaymentMonth", "lastBookedDate"}
        ) - set(position):
            fail("备份项目字段不完整")
        for revision in position["revisions"]:
            if set(revision) != {
                "id",
                "sequence",
                "amount",
                "date",
                "notes",
                "reason",
                "createdAt",
                "updatedAt",
            }:
                fail("备份历史字段不完整")
    ids = {p["id"]: p for p in b["positions"]}
    origins = [p.get("importedFromId") or p["id"] for p in b["positions"]]
    if len(ids) != len(b["positions"]) or len(set(origins)) != len(origins):
        fail("备份内包含重复项目")
    revs = {}
    icon_ids = set()
    for icon in b["icons"]:
        UUID(icon["id"])
        if icon["id"] in icon_ids:
            fail("图标关联无效")
        icon_ids.add(icon["id"])
        raw = base64.b64decode(icon["image"], validate=True)
        if (
            base64.b64encode(raw).decode() != icon["image"]
            or hashlib.sha256(raw).hexdigest() != icon["hash"]
        ):
            fail("图标内容或校验值无效")
        normalize(raw)
        from PIL import Image

        image = Image.open(io.BytesIO(raw))
        if image.format != "PNG" or max(image.size) > 256:
            fail("备份图标必须是规范的 PNG")
    for p in b["positions"]:
        UUID(p["id"])
        if p.get("iconId") and p["iconId"] not in icon_ids:
            fail("图标关联无效")
        sample = {
            k: p[k]
            for k in (
                "name",
                "category",
                "groupName",
                "kind",
                "side",
                "currency",
                "notes",
                "archived",
                "hidden",
                "included",
            )
        }
        PositionInput.model_validate(
            {
                **sample,
                "amount": "0",
                "date": p["revisions"][0]["date"] if p["revisions"] else "1900-01-01",
            }
        )
        if p["currency"] not in b["currencies"]:
            fail("币种清单不完整")
        sequences = set()
        for rev in p["revisions"]:
            UUID(rev["id"])
            RevisionInput.model_validate(
                {k: rev[k] for k in ("amount", "date", "notes", "reason")}
            )
            if rev["id"] in revs or rev["sequence"] in sequences:
                fail("重复历史记录")
            if (
                rev["sequence"] <= 0
                or rev["sequence"] > 2147483647
                or len(rev["date"]) != 16
            ):
                fail("历史顺序无效")
            if p["kind"] != "account" and dec(rev["amount"]) < 0:
                fail("仅账户支持负余额")
            sequences.add(rev["sequence"])
            revs[rev["id"]] = (p, rev)
        if p.get("lastRepaymentMonth") and (
            p["kind"] != "account" or p["side"] != "liability"
        ):
            fail("还款月份仅适用于欠款账户")
        if p.get("lastBookedDate") and p["kind"] != "account":
            fail("仅账户支持当天记账标记")
        if (
            p.get("metalType")
            or p.get("metalGrams")
            or p.get("autoValuation")
            or p.get("metalCostPerGram") is not None
        ):
            from ..metals import config

            if p["kind"] != "asset" or p["category"] != "gold":
                fail("贵金属估价关联无效")
            config(
                {
                    k: p[k]
                    for k in (
                        "metalType",
                        "metalGrams",
                        "metalCostPerGram",
                        "autoValuation",
                    )
                }
            )
        if not 0 < dec(p["metalPurity"]) <= 1:
            fail("纯度应大于 0 且不超过 1")
    used = set()
    seen = set()
    for t in b["transfers"]:
        TransferInput.model_validate(
            {
                k: t[k]
                for k in (
                    "sourceId",
                    "targetId",
                    "amount",
                    "received",
                    "fee",
                    "operation",
                    "date",
                    "notes",
                )
            }
        )
        source = ids.get(t["sourceId"])
        target = ids.get(t["targetId"])
        origin = t.get("importedFromId") or t["id"]
        if (
            origin in seen
            or not source
            or not target
            or source["kind"] != "account"
            or source["currency"] != t["sourceCurrency"]
            or target["currency"] != t["targetCurrency"]
        ):
            fail("转账关联无效")
        seen.add(origin)
        if t["operation"] == "transfer":
            if target["kind"] != "account":
                fail("转账关联无效")
        elif (
            source["side"] != "asset"
            or not (
                target["kind"] == "debt"
                or (t["operation"] == "repay" and target["kind"] == "account")
            )
            or target["side"]
            != ("liability" if t["operation"] in ("borrow", "repay") else "asset")
        ):
            fail("转账关联无效")
        if source["currency"] == target["currency"] and dec(t["amount"]) != dec(
            t["received"]
        ):
            fail("同币种转账金额不一致")
        sd, td, sr, tr = movement_deltas(
            t["operation"],
            t["amount"],
            t["received"],
            t["fee"],
            source["side"],
            target["side"],
        )
        for p, rid, reason, delta in (
            (source, t["sourceRevisionId"], sr, sd),
            (target, t["targetRevisionId"], tr, td),
        ):
            ordered = sorted(
                p["revisions"], key=lambda x: (x["date"], x["sequence"], x["createdAt"])
            )
            index = next((i for i, v in enumerate(ordered) if v["id"] == rid), -1)
            if rid in used or index < 0:
                fail("转账历史与双方金额不一致")
            v = ordered[index]
            before = dec(ordered[index - 1]["amount"]) if index else dec(0)
            if (
                v["reason"] != reason
                or v["date"] != t["date"]
                or dec(v["amount"]) - before != delta
            ):
                fail("转账历史与双方金额不一致")
            used.add(rid)
    if any(rev["reason"] in PAIRED and id not in used for id, (_, rev) in revs.items()):
        fail("缺少配对转账记录")
    seen = set()
    for link in b["links"]:
        source = ids.get(link["sourceId"])
        target = ids.get(link["targetId"])
        key = (link["sourceId"], link["targetId"])
        if (
            not source
            or not target
            or source["kind"] != "debt"
            or target["kind"] == "debt"
            or key in seen
        ):
            fail("关联关系无效")
        seen.add(key)
    seen = set()
    for v in b["rates"]:
        key = (v["currency"], v["baseCurrency"], v["date"])
        money(v["rate"], False, True, 12)
        check_date(v["date"])
        if (
            key in seen
            or key[0] == key[1]
            or v["source"] not in ("manual", "frankfurter")
        ):
            fail("重复汇率或汇率无效")
        seen.add(key)
    seen = set()
    for plan in b["schedules"]:
        ScheduleInput.parse(
            {
                k: plan[k]
                for k in (
                    "name",
                    "operation",
                    "sourceId",
                    "targetId",
                    "amount",
                    "received",
                    "nextAt",
                    "intervalDays",
                    "notes",
                )
            }
        )
        source = ids.get(plan["sourceId"])
        target = ids.get(plan["targetId"])
        origin = plan.get("importedFromId") or plan["id"]
        if (
            origin in seen
            or not source
            or source["kind"] != "account"
            or (
                plan["operation"] == "expense"
                and (source["side"] != "asset" or plan["targetId"])
            )
            or (
                plan["operation"] == "transfer"
                and (
                    not target
                    or target["kind"] != "account"
                    or (
                        source["currency"] == target["currency"]
                        and dec(plan["amount"]) != dec(plan["received"])
                    )
                )
            )
        ):
            fail("计划账户关联无效")
        seen.add(origin)
    return b


def validate(b):
    try:
        return _validate(b)
    except HTTPException:
        raise
    except (KeyError, ValueError, TypeError, AttributeError):
        fail("备份数据字段缺失或格式无效")

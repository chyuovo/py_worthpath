"""Cross-check web and mini-program ledger operations on the configured test API."""

from datetime import date, timedelta
from uuid import uuid4

import pytest
from mysql_support import make

from app.common import today

pytestmark = pytest.mark.mysql


def test_same_minute_pagination_uses_the_sibling_or_prior_day_balance(users):
    user, stranger = users
    day = today()
    previous = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
    created = user.post(
        "/positions",
        json={
            "name": "pagination",
            "kind": "account",
            "side": "asset",
            "category": "bank",
            "currency": "CNY",
            "amount": "100",
            "date": previous,
            "notes": "keep me",
        },
    )
    assert created.status_code == 201, created.text
    pid = created.json()["id"]
    path = "/positions/" + pid
    ids = []
    for amount in ("90", "95.12345678", "105.12345678"):
        saved = user.post(
            path + "/revisions",
            json={
                "amount": amount,
                "date": day + "T00:00",
                "reason": "balance",
            },
        )
        assert saved.status_code == 201, saved.text
        ids.append(saved.json()["id"])
    assert user.get(path).json()["activityDate"] == day
    query = {"from": day, "to": day, "positionId": pid, "limit": 2}
    first = user.get("/history", params=query).json()
    assert [item["id"] for item in first["items"]] == ids[:0:-1]
    assert first["items"][0]["delta"] == "10"
    assert first["items"][1]["before"] == "90"
    assert first["nextCursor"]
    second = user.get(
        "/history", params={**query, "cursor": first["nextCursor"]}
    ).json()
    [last] = second["items"]
    assert (last["id"], last["before"], last["delta"]) == (ids[0], "100", "-10")
    assert second["nextCursor"] is None
    assert stranger.get("/history", params=query).json()["items"] == []
    assert stranger.get(path + "/history").status_code == 404
    assert user.patch(
        path, json={"name": "new name", "category": "bank", "archived": True}
    ).is_success
    assert user.patch(path, json={"name": "renamed", "category": "bank"}).is_success
    meta = user.get(path).json()
    assert meta["archived"] and meta["notes"] == "keep me"


def test_repayment_edit_and_visibility_cover_both_sides(users):
    user, stranger = users
    payer = make(user, "payer", "100")
    card = make(user, "card", "35", "liability")
    body = dict(
        sourceId=payer,
        targetId=card,
        operation="repay",
        amount="10",
        received="10",
        fee="-0.00000001",
        date=today(),
        requestId=str(uuid4()),
    )
    created = user.post("/transfers", json=body)
    assert created.status_code == 201, created.text
    movement = created.json()["id"]
    assert user.post("/transfers", json=body).json()["id"] == movement
    for position in (payer, card):
        [row] = user.get("/transfers", params={"positionId": position}).json()["items"]
        assert row["id"] == movement
    revision_path = "/transfers/revision/" + row["sourceRevisionId"]
    assert user.get(revision_path).json() == row
    assert stranger.get(revision_path).status_code == 404
    update = {**body, "amount": "12", "received": "12"}
    del update["requestId"]
    assert user.put("/transfers/" + movement, json=update).is_success
    assert user.get("/positions/" + payer).json()["amount"] == "88.00000001"
    assert user.get("/positions/" + card).json()["amount"] == "23"
    response = user.patch(
        "/positions/" + card,
        json={"name": "card", "category": "credit_card", "hidden": True},
    )
    assert response.is_success, response.text
    assert user.get(revision_path).status_code == 404
    assert user.get("/transfers", params={"positionId": payer}).json()["items"] == []
    assert user.delete("/transfers/" + movement).status_code == 404

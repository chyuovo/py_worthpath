"""Helpers shared by integration tests that run against the configured API."""

import os

from app.common import today

API_URL = os.getenv("TEST_API_URL", "http://127.0.0.1:3100/api").rstrip("/")
ROOT_URL = API_URL.removesuffix("/api")


def make(c, name, amount, side="asset", kind="account", hidden=False):
    res = c.post(
        "/positions",
        json=dict(
            name=name,
            amount=amount,
            side=side,
            kind=kind,
            hidden=hidden,
            category="credit_card"
            if side == "liability" and kind == "account"
            else "other",
            currency="CNY",
            date=today(),
        ),
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]

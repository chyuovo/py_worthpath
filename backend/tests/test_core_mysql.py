"""Real MySQL integration: only UUID-tagged users created here are removed."""

import secrets
import uuid

import httpx
import pytest
from mysql_support import API_URL, make
from sqlalchemy import delete

from app.common import today
from app.database import transaction
from app.models import User

pytestmark = pytest.mark.mysql


def test_mysql_core(users):
    a, b = users
    assert a.get("/auth/me").status_code == 200
    source = make(a, "migration source", "100.12345678")
    target = make(a, "migration card", "20", "liability")
    hidden = make(a, "migration hidden", "88", hidden=True)
    assert b.get("/positions/" + source).status_code == 404
    assert a.get("/positions/" + hidden).status_code == 404
    assert len(a.get("/positions").json()) == 2
    v = dict(
        sourceId=source,
        targetId=target,
        amount="10.00000001",
        received="10.00000001",
        fee="-0.00000001",
        date=today(),
        requestId=str(uuid.uuid4()),
    )
    first = a.post("/transfers", json=v)
    assert first.status_code == 201, first.text
    second = a.post("/transfers", json=v)
    assert second.status_code == 201 and second.json() == first.json()
    assert a.get("/positions/" + source).json()["amount"] == "90.12345678"
    assert a.get("/positions/" + target).json()["amount"] == "9.99999999"
    conflict = a.post("/transfers", json={**v, "amount": "11", "received": "11"})
    assert conflict.status_code == 409
    before = a.get("/positions/" + source).json()["amount"]
    bad = a.post(
        "/transfers", json={**v, "requestId": str(uuid.uuid4()), "operation": "collect"}
    )
    assert bad.status_code == 400
    assert a.get("/positions/" + source).json()["amount"] == before
    h = a.get("/positions/" + source + "/history?limit=1").json()
    assert len(h["items"]) == 1 and h["nextCursor"]
    assert (
        a.get(
            "/positions/" + source + "/history",
            params={"cursor": h["nextCursor"], "limit": 1},
        ).json()["items"][0]["reason"]
        == "initial"
    )
    assert a.get("/overview").json()["net"] == "80.12"
    assert a.delete("/transfers/" + first.json()["id"]).status_code == 200
    assert a.get("/positions/" + source).json()["amount"] == "100.12345678"
    assert a.get("/positions/" + target).json()["amount"] == "20"
    assert a.post("/positions", json={"bad": True}).status_code == 400
    assert "detail" not in a.post("/positions", json={"bad": True}).json()


def test_csrf_and_readonly(users):
    a, b = users
    assert httpx.post(API_URL + "/auth/login", json={}).status_code == 403
    id = b.get("/auth/me").json()["id"]
    with transaction() as s:
        s.get(User, id).role = "readonly"
    assert b.post("/positions", json={}).status_code == 403
    assert b.get("/positions").status_code == 200


def test_public_registration_session_and_username_uniqueness():
    name = "py_register_" + uuid.uuid4().hex[:16]
    credentials = dict(username=name, password=secrets.token_urlsafe(24))
    origin = {"Origin": "http://localhost:5173"}
    try:
        with httpx.Client(base_url=API_URL, timeout=30) as client:
            register = "/auth/register"
            assert client.post(register, json=credentials).status_code == 403
            for invalid in (
                {**credentials, "role": "admin"},
                {**credentials, "password": "short"},
                {**credentials, "password": "字" * 25},
            ):
                r = client.post(register, json=invalid, headers=origin)
                assert r.status_code == 400, r.text
                assert "set-cookie" not in r.headers

            r = client.post(register, json=credentials, headers=origin)
            assert r.status_code == 201, r.text
            assert r.json()["role"] == "user"
            assert r.json()["mustChangePassword"] is False
            assert "HttpOnly" in r.headers["set-cookie"]
            profile = client.get("/auth/me").json()
            assert profile["username"] == name
            assert profile["baseCurrency"] == "CNY"
            assert client.get("/positions").json() == []
            assert client.get("/admin/users").status_code == 403

            duplicate = client.post(
                register, json={**credentials, "username": name.upper()}, headers=origin
            )
            assert duplicate.status_code == 409, duplicate.text
            assert "set-cookie" not in duplicate.headers
            assert client.get("/auth/me").json()["id"] == profile["id"]
            assert client.post("/auth/logout", headers=origin).status_code == 201
            assert client.get("/auth/me").status_code == 401
            assert (
                client.post("/auth/login", json=credentials, headers=origin).status_code
                == 201
            )
    finally:
        with transaction(write=True) as s:
            s.execute(delete(User).where(User.username == name))


def test_bearer_session_cors_rotation_and_logout():
    credentials = {
        "username": "py_bearer_" + uuid.uuid4().hex[:16],
        "password": secrets.token_urlsafe(24),
    }
    token_mode = {"X-WorthPath-Auth": "bearer"}
    external = {"Origin": "https://preview.example"}
    browser_origin = {"Origin": "http://localhost:5173"}

    def authorization(token):
        return {"Authorization": "Bearer " + token, **external}

    try:
        with httpx.Client(base_url=API_URL, timeout=30) as client:
            preflight = client.options(
                "/auth/login",
                headers={
                    **external,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "authorization, content-type, x-worthpath-auth",
                },
            )
            assert preflight.status_code == 200, preflight.text
            assert preflight.headers["access-control-allow-origin"] == "*"
            assert "access-control-allow-credentials" not in preflight.headers
            registered = client.post(
                "/auth/register", json=credentials, headers=token_mode
            )
            assert registered.status_code == 201, registered.text
            token = registered.json()["accessToken"]
            assert registered.json()["tokenType"] == "Bearer"
            assert "set-cookie" not in registered.headers
            me = client.get("/auth/me", headers=authorization(token))
            assert (
                me.status_code == 200
                and me.json()["username"] == credentials["username"]
            )
            assert me.headers["access-control-allow-origin"] == "*"
            assert "access-control-allow-credentials" not in me.headers
            assert (
                client.patch(
                    "/settings", json={"sessionHours": 48}, headers=authorization(token)
                ).status_code
                == 200
            )

            cookie_login = client.post(
                "/auth/login", json=credentials, headers=browser_origin
            )
            assert (
                cookie_login.status_code == 201
                and "accessToken" not in cookie_login.json()
            )
            assert client.get("/auth/me").status_code == 200
            assert (
                client.get("/auth/me", headers={**token_mode, **external}).status_code
                == 401
            )
            assert (
                client.get("/auth/me", headers=authorization("malformed")).status_code
                == 401
            )
            assert client.post("/auth/lock", headers=external).status_code == 403

            new_password = secrets.token_urlsafe(24)
            updated = client.patch(
                "/auth/credentials",
                headers=authorization(token),
                json={
                    "currentPassword": credentials["password"],
                    "newPassword": new_password,
                },
            )
            assert updated.status_code == 200 and "set-cookie" not in updated.headers
            new_token = updated.json()["accessToken"]
            assert (
                client.get("/auth/me", headers=authorization(token)).status_code == 401
            )
            assert (
                client.post(
                    "/auth/logout", headers=authorization(new_token)
                ).status_code
                == 201
            )
            assert (
                client.get("/auth/me", headers=authorization(new_token)).status_code
                == 401
            )
            logged_in = client.post(
                "/auth/login",
                json={**credentials, "password": new_password},
                headers={**external, **token_mode},
            )
            assert (
                logged_in.status_code == 201
                and len(logged_in.json()["accessToken"]) == 64
            )
    finally:
        with transaction(write=True) as s:
            s.execute(delete(User).where(User.username == credentials["username"]))

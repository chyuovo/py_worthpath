"""Exercise mini program auth with a mocked WeChat provider and isolated users."""

import io
import json
import secrets
from contextlib import closing
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.exc import OperationalError

from app import wechat
from app.common import today
from app.database import transaction
from app.http import endpoint
from app.http.application import create_app
from app.models import User

ORIGIN = "https://app.example"
APP_ID = "wx0123456789abcdef"


@pytest.fixture
def environment(monkeypatch):
    monkeypatch.setenv("WEB_ORIGIN", ORIGIN)
    monkeypatch.setenv("API_ALLOWED_HOSTS", "testserver")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    monkeypatch.setenv("NETWORK_RATE_LIMIT_ENABLED", "false")
    monkeypatch.setenv("WECHAT_APP_ID", APP_ID)
    monkeypatch.setenv("WECHAT_APP_SECRET", "wechat-fixture-secret")


def client():
    return TestClient(create_app(), headers={"Origin": ORIGIN})


def test_unconfigured_wechat_does_not_require_a_database(environment, monkeypatch):
    monkeypatch.delenv("WECHAT_APP_ID")
    with closing(client()) as browser:
        assert browser.get(wechat.LOGIN_PATH).json() == {"enabled": False}
        unavailable = browser.post(wechat.LOGIN_PATH, json={"code": "fixture"})
        assert unavailable.status_code == 503
        assert "set-cookie" not in unavailable.headers
        rejected = browser.post(
            wechat.LOGIN_PATH,
            json={"code": "fixture"},
            headers={"Origin": "https://unknown.example"},
        )
        assert rejected.status_code == 403


def test_wechat_provider_accepts_only_verified_openid(monkeypatch):
    def reply(url, timeout):
        address = urlsplit(url)
        assert address.scheme == "https" and address.netloc == "api.weixin.qq.com"
        assert address.path == "/sns/jscode2session"
        assert parse_qs(address.query) == {
            "appid": [APP_ID],
            "secret": ["fixture"],
            "js_code": ["one-time"],
            "grant_type": ["authorization_code"],
        }
        assert timeout == 5
        return io.BytesIO(json.dumps(payload).encode())

    monkeypatch.setattr(wechat, "urlopen", reply)
    payload = {"openid": "verified_OpenID", "session_key": "not-an-app-session"}
    assert wechat.exchange_code(APP_ID, "fixture", "one-time") == "verified_OpenID"
    payload = {"errcode": 40029, "errmsg": "sensitive upstream message"}
    with pytest.raises(HTTPException) as error:
        wechat.exchange_code(APP_ID, "fixture", "one-time")
    assert error.value.status_code == 400
    assert "sensitive" not in error.value.detail


def test_wechat_redeems_code_once_when_transaction_retries(environment, monkeypatch):
    codes = []
    attempts = []

    def exchange(app_id, secret, code):
        codes.append(code)
        return "verified-identity"

    def execute(request, response, body):
        attempts.append(body)
        if len(attempts) == 1:
            response.set_cookie("wp_session", "rolled-back")
            raise OperationalError("fixture", {}, Exception(1213, "retry"))
        response.set_cookie("wp_session", "committed")
        return {"ok": True}

    monkeypatch.setattr(wechat, "exchange_code", exchange)
    monkeypatch.setattr(endpoint, "execute_request", execute)
    with closing(client()) as browser:
        response = browser.post(wechat.LOGIN_PATH, json={"code": "only-once"})
    assert response.status_code == 201
    assert codes == ["only-once"] and len(attempts) == 2 and attempts[0] is attempts[1]
    assert len(response.headers.get_list("set-cookie")) == 1
    assert response.cookies["wp_session"] == "committed"


@pytest.mark.mysql
def test_wechat_account_binding_and_password_setup_mysql(environment, monkeypatch):
    # Calls through the real HTTP entry point with a fresh mock code per request.
    monkeypatch.setattr(
        wechat, "exchange_code", lambda app_id, secret, code: code.split(":")[0]
    )
    main_account, linked, new_account = client(), client(), client()
    ids = []
    suffix = uuid4().hex
    original = {
        "username": "wechat_existing_" + suffix,
        "password": secrets.token_urlsafe(18),
    }
    new_credentials = {
        "username": "wechat_new_" + suffix,
        "password": secrets.token_urlsafe(18),
    }

    def send(browser, open_id, action=None, **fields):
        body = {"code": f"{open_id}-{suffix}:{uuid4().hex}", **fields}
        if action:
            body["action"] = action
        return browser.post(wechat.LOGIN_PATH, json=body)

    try:
        assert linked.get(wechat.LOGIN_PATH).json() == {"enabled": True}
        created = main_account.post("/api/auth/register", json=original)
        assert created.status_code == 201, created.text
        original_id = main_account.get("/api/auth/me").json()["id"]
        ids.append(original_id)
        position = main_account.post(
            "/api/positions",
            json={
                "name": "wechat test",
                "amount": "25.08",
                "side": "asset",
                "kind": "account",
                "category": "other",
                "currency": "CNY",
                "date": today(),
            },
        )
        assert position.status_code == 201, position.text

        first = send(linked, "wechat-existing")
        assert first.status_code == 200 and first.json() == {"needsAccount": True}
        assert "set-cookie" not in first.headers
        assert linked.get("/api/auth/me").status_code == 401
        assert (
            send(
                linked,
                "wechat-existing",
                "bind",
                **{**original, "password": "incorrect"},
            ).status_code
            == 401
        )
        with transaction(write=True) as session:
            session.get(User, original_id).mustChangePassword = True
        assert send(linked, "wechat-existing", "bind", **original).status_code == 403
        with transaction(write=True) as session:
            session.get(User, original_id).mustChangePassword = False
        attached = send(linked, "wechat-existing", "bind", **original)
        assert attached.status_code == 201, attached.text
        assert linked.get("/api/auth/me").json()["id"] == original_id
        assert linked.get(f"/api/positions/{position.json()['id']}").status_code == 200
        assert linked.post("/api/auth/logout").status_code == 201
        assert send(linked, "wechat-existing").status_code == 201
        assert send(new_account, "wechat-new", "bind", **original).status_code == 409

        skipped = send(new_account, "wechat-new", "create")
        assert skipped.status_code == 201, skipped.text
        profile = new_account.get("/api/auth/me").json()
        ids.append(profile["id"])
        assert profile["hasPassword"] is False
        assert new_account.get("/api/positions").json() == []
        assert (
            main_account.post(
                "/api/auth/login",
                json={
                    "username": profile["username"],
                    "password": original["password"],
                },
            ).status_code
            == 401
        )
        assert send(new_account, "wechat-new", "bind", **original).status_code == 409

        def credentials(open_id, values):
            return new_account.post(
                wechat.CREDENTIALS_PATH,
                json={
                    "code": f"{open_id}-{suffix}:{uuid4().hex}",
                    **values,
                },
            )

        assert credentials("wechat-existing", new_credentials).status_code == 403
        assert credentials("wechat-new", original).status_code == 409
        old_cookie = new_account.cookies["wp_session"]
        saved = credentials("wechat-new", new_credentials)
        assert saved.status_code == 201, saved.text
        assert new_account.cookies["wp_session"] != old_cookie
        updated = new_account.get("/api/auth/me").json()
        assert updated["id"] == profile["id"] and updated["hasPassword"] is True
        assert credentials("wechat-new", new_credentials).status_code == 409
        assert new_account.post("/api/auth/logout").status_code == 201
        assert (
            new_account.post("/api/auth/login", json=new_credentials).status_code == 201
        )
        assert new_account.get("/api/auth/me").json()["id"] == profile["id"]

        with transaction(write=True) as session:
            session.get(User, original_id).banned = True
        assert send(linked, "wechat-existing").status_code == 403
    finally:
        for browser in (main_account, linked, new_account):
            browser.close()
        if ids:
            with transaction(write=True) as session:
                session.execute(delete(User).where(User.id.in_(ids)))

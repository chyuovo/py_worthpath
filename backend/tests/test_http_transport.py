"""Exercise the real HTTP boundary with an isolated unit-of-work double, never MySQL."""

from contextlib import contextmanager
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.http import endpoint, execution
from app.http.application import create_app
from app.http.security import allowed_origin, install_security


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("WEB_ORIGIN", "https://web.example")
    monkeypatch.setenv("API_ALLOWED_HOSTS", "testserver")
    app = create_app()
    # Without the context-manager lifecycle, no bootstrap/maintenance/database startup runs.
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def unit_of_work(monkeypatch):
    calls = []
    session = SimpleNamespace(flush=lambda: calls.append("flush"))

    @contextmanager
    def transaction(write=False):
        calls.append(("begin", write))
        try:
            yield session
            calls.append("commit")
        except Exception:
            calls.append("rollback")
            raise

    monkeypatch.setattr(execution, "transaction", transaction)
    monkeypatch.setattr(
        execution.auth, "context", lambda *_: SimpleNamespace(userId="test-user")
    )
    return calls


def test_get_head_post_and_precision(client, unit_of_work, monkeypatch):
    seen = []

    def dispatch(session, principal, request, response, body):
        seen.append((principal, request.method, body))
        response.set_cookie("wp_session", "fixture")
        return {"amount": Decimal("9999999999999999.99999999")}

    monkeypatch.setattr(execution, "dispatch", dispatch)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["amount"] == "9999999999999999.99999999"
    assert seen[-1][0] is None
    assert ("begin", False) in unit_of_work
    response = client.head("/api/health")
    assert response.status_code == 200 and response.content == b""
    assert seen[-1][1] == "GET"
    response = client.post(
        "/api/positions",
        json={"amount": "0.00000001"},
        headers={"Origin": "https://web.example"},
    )
    assert response.status_code == 201
    assert seen[-1][0].userId == "test-user"
    assert seen[-1][2]["amount"] == "0.00000001"
    assert ("begin", True) in unit_of_work
    assert response.cookies["wp_session"] == "fixture"
    assert int(response.headers["content-length"]) == len(response.content)
    assert response.headers["cache-control"] == "no-store"


def test_origin_host_and_json_limits(client, monkeypatch):
    def no_database(*_):
        raise AssertionError("rejected requests must not enter the unit of work")

    monkeypatch.setattr(endpoint, "execute_request", no_database)
    assert client.post("/api/auth/login", json={}).status_code == 403
    assert (
        client.post(
            "/api/auth/login", json={}, headers={"Origin": "https://evil.example"}
        ).status_code
        == 403
    )
    assert (
        client.get("/api/health", headers={"Host": "evil.example"}).status_code == 403
    )
    headers = {"Origin": "https://web.example", "Content-Type": "application/json"}
    response = client.post("/api/auth/login", content="{", headers=headers)
    assert response.status_code == 400 and "JSON" in response.json()["message"]
    response = client.post(
        "/api/auth/login", content=b"x" * (8 * 1024 * 1024 + 1), headers=headers
    )
    assert response.status_code == 413


@pytest.mark.parametrize("code", [1205, 1213])
def test_deadlock_retries_keep_identical_request(client, monkeypatch, code):
    attempts = []

    def execute(request, response, body):
        attempts.append(body)
        if len(attempts) < 3:
            raise OperationalError("fixture", {}, Exception(code, "retry"))
        return {"ok": True}

    monkeypatch.setattr(endpoint, "execute_request", execute)
    response = client.post(
        "/api/transfers",
        json={"requestId": "stable", "amount": "1.00000001"},
        headers={"Origin": "https://web.example"},
    )
    assert response.status_code == 201 and len(attempts) == 3
    assert all(body is attempts[0] for body in attempts)


def test_non_deadlock_not_retried_and_errors_are_private(client, monkeypatch):
    attempts = []

    def execute(*_):
        attempts.append(1)
        raise OperationalError(
            "private statement", {}, Exception(2003, "private credential")
        )

    monkeypatch.setattr(endpoint, "execute_request", execute)
    response = client.get("/api/health")
    assert response.status_code == 500 and len(attempts) == 1
    assert "private" not in response.text


def test_retry_limit_and_rollback(client, unit_of_work, monkeypatch):
    def dispatch(*_):
        raise OperationalError("fixture", {}, Exception(1213, "retry"))

    monkeypatch.setattr(execution, "dispatch", dispatch)
    response = client.get("/api/health")
    assert response.status_code == 500
    assert unit_of_work.count("rollback") == 4
    assert "commit" not in unit_of_work


def test_binary_response_and_rollback(client, unit_of_work, monkeypatch):
    monkeypatch.setattr(
        execution,
        "dispatch",
        lambda *_: Response(b"fixture", media_type="application/zip"),
    )
    response = client.get("/api/backup")
    assert response.content == b"fixture"
    assert ("begin", True) in unit_of_work

    def failed(*_):
        raise HTTPException(409, "state conflict")

    monkeypatch.setattr(execution, "dispatch", failed)
    response = client.get("/api/positions")
    assert response.status_code == 409
    assert response.json() == {"message": "state conflict"}
    assert unit_of_work[-1] == "rollback"


def test_factory_origins_are_isolated(monkeypatch):
    apps = []
    for origin in ["https://first.example", "https://second.example"]:
        app = FastAPI()
        install_security(app, [origin])
        app.post("/api/probe")(lambda: {"ok": True})
        apps.append(TestClient(app))
    monkeypatch.setenv("API_ALLOWED_HOSTS", "testserver")
    for index, client in enumerate(apps):
        accepted = ["https://first.example", "https://second.example"][index]
        rejected = ["https://second.example", "https://first.example"][index]
        assert (
            client.post("/api/probe", headers={"Origin": accepted}).status_code == 200
        )
        assert (
            client.post("/api/probe", headers={"Origin": rejected}).status_code == 403
        )
    assert not allowed_origin("https://first.example/path", ["https://first.example"])


def test_route_methods_and_unknown_paths(client):
    assert (
        client.put("/api/health", headers={"Origin": "https://web.example"}).status_code
        == 404
    )
    assert client.get("/api/unknown").json() == {"message": "Cannot GET /api/unknown"}


def test_multipart_icon_limits_and_backup_stream(client, monkeypatch, tmp_path):
    from app.http import body as decoder

    calls = []

    def execute(request, response, body):
        calls.append(body)
        if "_filePath" in body:
            path = body["_filePath"]
            assert path.read_bytes() == b"zip-fixture"
            return {"size": path.stat().st_size}
        return {"name": body["name"], "size": len(body["_file"])}

    monkeypatch.setattr(endpoint, "execute_request", execute)
    monkeypatch.setattr(decoder, "ROOT", tmp_path)
    headers = {"Origin": "https://web.example"}
    response = client.post(
        "/api/icons/upload",
        files={"file": ("fixture.png", b"icon-fixture")},
        data={"name": "fixture"},
        headers=headers,
    )
    assert response.status_code == 201 and response.json() == {
        "name": "fixture",
        "size": 12,
    }
    response = client.post(
        "/api/icons/upload",
        files={"file": ("large.png", b"x" * (2 * 1024 * 1024 + 1))},
        headers=headers,
    )
    assert response.status_code == 413 and len(calls) == 1
    response = client.post(
        "/api/backup/upload",
        files={"file": ("fixture.zip", b"zip-fixture")},
        headers=headers,
    )
    assert response.status_code == 201 and response.json() == {"size": 11}
    assert calls[-1]["_filePath"].parent == tmp_path / "runtime/imports"


def test_route_registry_covers_http_templates():
    from app.http.dispatch import ROUTE_HANDLERS
    from app.routes import ROUTES

    assert len(ROUTE_HANDLERS) == len(ROUTES)
    assert (
        ROUTE_HANDLERS["GET", "/api/admin/users"]
        is not ROUTE_HANDLERS["GET", "/api/admin/icons"]
    )
    assert (
        ROUTE_HANDLERS["GET", "/api/history"]
        is ROUTE_HANDLERS["POST", "/api/positions"]
    )


def test_dispatch_rejects_wrong_method_before_domain_code():
    from app.http.dispatch import dispatch

    request = SimpleNamespace(
        method="PATCH", scope={"route": SimpleNamespace(path="/api/transfers/{id}")}
    )
    with pytest.raises(HTTPException) as exc:
        dispatch(None, None, request, None, {})
    assert exc.value.status_code == 404


def test_calendar_and_history_filters_require_full_days(client, unit_of_work):
    for path in (
        "/api/calendar/day?date=2025-01-01T15:20",
        "/api/history?from=2025-01-01T15:20",
        "/api/trend?from=2025-01-01T15:20",
    ):
        assert client.get(path).status_code == 400, path
    assert unit_of_work.count("rollback") == 3


def test_unknown_or_duplicated_route_fails_at_registration():
    from app.http.dispatch import build_registry

    route = {"method": "GET", "path": "/api/overview"}
    for bad_routes in [[route, route], [{"method": "GET", "path": "/api/unowned"}]]:
        with pytest.raises(ValueError):
            build_registry(bad_routes)


@pytest.mark.parametrize(
    "value", [{"_filePath": "placeholder"}, {"_file": "placeholder"}, None, []]
)
def test_http_file_markers_can_only_come_from_parsed_form(client, unit_of_work, value):
    import json

    response = client.post(
        "/api/backup/upload",
        content=json.dumps(value),
        headers={"Origin": "https://web.example", "Content-Type": "application/json"},
    )
    assert response.status_code == 400
    assert not unit_of_work


def test_backup_file_lives_across_retries_then_is_removed(
    client, unit_of_work, monkeypatch, tmp_path
):
    from app.http import body as decoder

    monkeypatch.setattr(decoder, "ROOT", tmp_path)
    attempts = []

    def work(session, principal, request, response, body):
        path = body["_filePath"]
        attempts.append(path)
        assert path.read_bytes() == b"zip-fixture"
        if len(attempts) == 1:
            raise OperationalError("fixture", {}, Exception(1213, "retry"))
        return {"ok": True}

    monkeypatch.setattr(execution, "dispatch", work)
    response = client.post(
        "/api/backup/upload",
        files={"file": ("backup.zip", b"zip-fixture")},
        headers={"Origin": "https://web.example"},
    )
    assert response.status_code == 201
    assert len(attempts) == 2 and attempts[0] == attempts[1]
    assert not attempts[0].exists()
    assert unit_of_work.count("commit") == unit_of_work.count("rollback") == 1


def test_streamed_json_stops_after_first_oversized_chunk(monkeypatch):
    import asyncio

    from app.http import body as decoder

    class StreamingRequest:
        method = "POST"
        headers = {"content-type": "application/json"}

        async def stream(self):
            yield b"1" * (8 * 1024 * 1024)
            yield b"2"
            pytest.fail("decoder kept reading an oversized payload")

    with pytest.raises(HTTPException) as exc:
        asyncio.run(decoder.read_body(StreamingRequest()))
    assert exc.value.status_code == 413


@pytest.mark.parametrize("days", [None, 1, 30])
def test_agent_connection_retains_supported_durations(days, monkeypatch):
    from app import agent_management as management
    from app.http.dispatch import dispatch

    request = SimpleNamespace(
        method="POST",
        path_params={},
        scope={"route": SimpleNamespace(path="/api/agent/tokens")},
    )
    user = SimpleNamespace(userId="user")
    session = SimpleNamespace(get=lambda *_: SimpleNamespace(passwordHash="fixture"))
    monkeypatch.setattr(management.auth, "limit", lambda *_: None)
    monkeypatch.setattr(management.auth, "compare", lambda *_: True)

    def issue(s, owner, name, scopes, duration):
        assert (
            owner == user.userId
            and name == "查看"
            and scopes == ["read"]
            and duration == days
        )
        return SimpleNamespace(id="connection", expiresAt=None), {
            "access_token": "local-fixture"
        }

    monkeypatch.setattr(management.oauth, "issue", issue)
    result = dispatch(
        session,
        user,
        request,
        None,
        {
            "name": " 查看 ",
            "scopes": ["read"],
            "days": days,
            "password": "fixture-value",
        },
    )
    assert result["id"] == "connection"


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/api/admin/users"),
        ("POST", "/api/admin/users"),
        ("PATCH", "/api/admin/users/{id}"),
        ("DELETE", "/api/admin/users/{id}"),
        ("GET", "/api/admin/icons"),
        ("DELETE", "/api/admin/icons/{id}"),
        ("POST", "/api/admin/icons/{id}/restore"),
    ],
)
def test_admin_actions_require_admin_before_data_access(method, path):
    from app.http.dispatch import dispatch

    request = SimpleNamespace(
        method=method,
        scope={"route": SimpleNamespace(path=path)},
        query_params={},
        path_params={"id": "target"},
    )
    session = SimpleNamespace(scalar=lambda _: SimpleNamespace(role="user"))
    with pytest.raises(HTTPException) as exc:
        dispatch(session, SimpleNamespace(userId="user"), request, None, {})
    assert exc.value.status_code == 403

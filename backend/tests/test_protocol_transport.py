"""Protocol-level regressions exercise the registered routes without real accounts."""

import asyncio
import base64
import hashlib
import json
from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app import agent_files, database, mcp, oauth
from app.http.application import create_app

ACCEPT = {"Accept": "application/json, text/event-stream"}


@pytest.fixture
def protocol(monkeypatch):
    monkeypatch.setenv("MCP_ALLOWED_HOSTS", "testserver")
    monkeypatch.setenv("API_ALLOWED_HOSTS", "testserver")
    monkeypatch.setenv("NETWORK_RATE_LIMIT_ENABLED", "false")
    monkeypatch.setattr(
        oauth,
        "urls",
        lambda: ("https://testserver/mcp", "https://testserver", "https://web.example"),
    )
    grant = SimpleNamespace(id="grant", userId="test-user", scopes=["read", "draft"])
    calls = []
    saved = []
    session = SimpleNamespace(
        add=saved.append, flush=lambda: None, scalar=lambda stmt: 0, get=lambda *_: None
    )

    @contextmanager
    def transaction(write=False):
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass
        else:
            calls.append("blocking")
        calls.append("write" if write else "read")
        try:
            yield session
        except BaseException:
            calls.append("rollback")
            raise
        else:
            calls.append("commit")

    monkeypatch.setattr(database, "transaction", transaction)
    monkeypatch.setattr(oauth, "bearer", lambda *_: grant)
    monkeypatch.setattr(oauth, "grant", lambda *_: grant)
    monkeypatch.setattr(agent_files, "TICKETS", {})
    client = TestClient(create_app(), raise_server_exceptions=False)
    return SimpleNamespace(
        client=client, session=session, calls=calls, grant=grant, saved=saved
    )


def test_discovery_registration_and_rejected_payloads(protocol):
    p = protocol
    issuer = p.client.get("/.well-known/oauth-authorization-server")
    assert issuer.json()["issuer"] == "https://testserver"
    assert not p.calls
    for invalid in ([], None):
        response = p.client.post("/register", json=invalid)
        assert response.status_code == 400
    assert not p.calls
    data = {
        "client_name": "test",
        "token_endpoint_auth_method": "none",
        "redirect_uris": ["https://web.example/return"],
    }
    result = p.client.post("/register", json=data)
    assert result.status_code == 201, result.text
    assert result.json()["redirect_uris"] == data["redirect_uris"]
    assert p.calls == ["write", "commit"]
    assert len(p.saved) == 1 and p.saved[0].id == result.json()["client_id"]
    assert (
        p.client.post("/token", data={"client_id": "unknown"}).json()["error"]
        == "invalid_client"
    )
    assert "blocking" not in p.calls


def test_authorization_redirect_and_code_exchange(protocol, monkeypatch):
    p = protocol
    resource = "https://testserver/mcp"
    redirect = "https://web.example/return"
    verifier = "unit-test-pkce-" * 4
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
    client = SimpleNamespace(
        id="fixture-client", metadata_={"redirect_uris": [redirect]}
    )
    p.session.get = lambda _, key: client if key == client.id else None
    p.session.flush = lambda: setattr(p.saved[-1], "id", "fixture-authorization")
    params = {
        "client_id": client.id,
        "resource": resource,
        "redirect_uri": redirect,
        "scope": "read draft",
        "response_type": "code",
        "code_challenge": challenge.decode().rstrip("="),
        "code_challenge_method": "S256",
        "state": "demo-state",
    }
    redirect_response = p.client.get(
        "/authorize", params=params, follow_redirects=False
    )
    assert redirect_response.status_code == 302
    assert redirect_response.headers["location"] == (
        "https://web.example/agent/authorize?agent_authorization=fixture-authorization"
    )
    authorization = p.saved[0]
    assert authorization.parameters["state"] == "demo-state"
    authorization.status = "approved"
    authorization.userId = p.grant.userId
    p.session.scalar = lambda _: authorization
    tokens = {"token_type": "Bearer", "access_token": "fixture", "scope": "read draft"}
    issued = []

    def issue(session, user_id, name, scopes, days, client_id, authorization_days):
        issued.append((user_id, scopes, client_id))
        return p.grant, tokens

    monkeypatch.setattr(oauth, "issue", issue)
    form = {
        "client_id": client.id,
        "resource": resource,
        "redirect_uri": redirect,
        "grant_type": "authorization_code",
        "code_verifier": verifier,
        "code": "sample",
    }
    response = p.client.post("/token", data=form)
    assert response.status_code == 200 and response.json() == tokens
    assert authorization.status == "used"
    assert p.client.post("/token", data=form).json()["error"] == "invalid_grant"
    assert issued == [(p.grant.userId, ["read", "draft"], client.id)]
    assert p.calls == ["write", "commit", "write", "commit", "write", "rollback"]


def rpc(p, method, params):
    return p.client.post(
        "/mcp",
        headers=ACCEPT,
        json={"method": method, "jsonrpc": "2.0", "id": 1, "params": params},
    )


def test_mcp_transport_error_shape_and_worker(protocol):
    p = protocol
    assert (
        rpc(p, "initialize", {}).json()["result"]["serverInfo"]["name"] == "WorthPath"
    )
    assert rpc(p, "initialize", None).json()["error"]["code"] == -32602
    assert rpc(p, "unknown", {}).json()["error"]["code"] == -32601
    assert "blocking" not in p.calls


def test_tool_retry_rolls_back_then_audits_once(protocol, monkeypatch):
    attempts = []

    def tool(s, grant, name, params):
        attempts.append(params)
        if len(attempts) == 1:
            raise OperationalError("fixture", {}, Exception(1213, "retry"))
        return {"ok": True}

    monkeypatch.setattr(mcp, "protocol_call", tool)
    result = rpc(
        protocol,
        "tools/call",
        {"name": "position_create", "arguments": {"name": "foo"}},
    )
    assert result.json()["result"]["structuredContent"]["data"] == {"ok": True}
    assert attempts == [{"name": "foo"}] * 2
    assert protocol.calls.count("rollback") == 1 and protocol.calls.count("write") == 2
    assert [x.status for x in protocol.saved] == ["success"]
    assert "blocking" not in protocol.calls


def test_failed_tool_returns_public_error_and_one_audit(protocol, monkeypatch):
    def tool(*_):
        raise HTTPException(400, "余额格式无效")

    monkeypatch.setattr(mcp, "protocol_call", tool)
    result = rpc(protocol, "tools/call", {"name": "position_create"}).json()["result"]
    assert result["isError"] is True
    assert result["content"] == [{"type": "text", "text": "余额格式无效"}]
    assert protocol.calls.count("rollback") == 1
    assert [x.status for x in protocol.saved] == ["error"]
    assert "blocking" not in protocol.calls


def test_nested_tool_status_is_preserved_without_placeholder(protocol, monkeypatch):
    data = {"status": {"state": "ready"}}
    monkeypatch.setattr(mcp, "protocol_call", lambda *_: data)
    result = rpc(protocol, "tools/call", {"name": "overview"}).json()["result"]
    text = json.loads(result["content"][0]["text"])
    assert text["data"] == data
    assert text["summary"] == "查询或操作已完成"


def test_file_validation_precedes_upload_and_token_is_checked_after_the_stream(
    protocol, monkeypatch
):
    p = protocol
    ticket = agent_files.issue(p.session, p.grant, "icon")
    path = "/api/agent/files/" + ticket["fileId"]
    assert p.client.get(path).status_code == 405
    p.calls.clear()
    uploaded = p.client.post(
        path, files={"file": ("icon.png", b"fixture", "image/png")}
    )
    assert uploaded.status_code == 200, uploaded.text
    assert uploaded.json()["uploaded"] is True
    assert p.calls == ["read", "commit", "read", "commit"]
    denied = agent_files.issue(p.session, p.grant, "icon")
    checks = []

    def check(*_):
        if checks:
            raise HTTPException(401, "expired")
        checks.append(True)
        return p.grant

    monkeypatch.setattr(oauth, "bearer", check)
    response = p.client.post(
        "/api/agent/files/" + denied["fileId"],
        files={"file": ("icon.png", b"fixture", "image/png")},
    )
    assert response.status_code == 401
    assert agent_files.status(p.grant, denied["fileId"])["uploaded"] is False


def test_incomplete_upload_is_not_published(protocol):
    p = protocol
    ticket = agent_files.issue(p.session, p.grant, "icon")
    path = "/api/agent/files/" + ticket["fileId"]
    interrupted = p.client.post(
        path,
        content=b'--test\r\nContent-Disposition: form-data; name="file"; filename="icon.png"\r\n\r\nunfinished',
        headers={"content-type": "multipart/form-data; boundary=test"},
    )
    assert interrupted.status_code == 400
    assert agent_files.status(p.grant, ticket["fileId"])["uploaded"] is False
    assert p.calls == ["read", "commit"]

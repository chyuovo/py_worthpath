import base64
import hashlib

# OAuth 与个人令牌：只保存摘要；PKCE 授权码一次性消费，刷新令牌每次轮换。
import os
import re
import secrets
import time
from datetime import datetime, timedelta
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, or_, select

from .auth import Context
from .common import digest, fail, now, one
from .config import flag
from .models import AgentAuthorization, AgentClient, AgentGrant, Session, User

SCOPES = ["read", "draft", "write", "hidden_read", "hidden_write"]
DAYS = [1, 3, 7, 30, 365, None]


def urls():
    resource = os.getenv("MCP_PUBLIC_URL", "http://localhost:3100/mcp")
    web = os.getenv("MCP_WEB_URL", "http://localhost:5173")
    u = urlsplit(resource)
    w = urlsplit(web)
    allow = flag("NETWORK_ALLOW_HTTP", os.getenv("NODE_ENV") != "production")
    if (
        u.path != "/mcp"
        or u.query
        or u.fragment
        or u.username
        or u.password
        or u.scheme not in (["http", "https"] if allow else ["https"])
    ):
        raise RuntimeError("Invalid MCP_PUBLIC_URL")
    if w.scheme not in (["http", "https"] if allow else ["https"]):
        raise RuntimeError("Invalid MCP_WEB_URL")
    # 与 URL.toString 一样规范化资源地址，避免大小写或默认端口使已有授权失配。
    host = u.hostname.encode("idna").decode().lower()
    if ":" in host:
        host = "[" + host + "]"
    port = u.port
    if port is not None and port != (443 if u.scheme == "https" else 80):
        host += ":" + str(port)
    resource = urlunsplit((u.scheme, host, "/mcp", "", ""))
    return resource, urlunsplit((u.scheme, host, "", "", "")), web


def web_link(key, id):
    web = urls()[2]
    u = urlsplit(web)
    path = u.path.rstrip("/") + (
        "/agent/authorize" if key == "agent_authorization" else "/agent/operation"
    )
    query = dict(parse_qsl(u.query, keep_blank_values=True))
    query[key] = id
    return urlunsplit((u.scheme, u.netloc, path, urlencode(query), u.fragment))


def valid_scopes(value):
    if (
        not isinstance(value, list)
        or not 1 <= len(value) <= 4
        or len(set(value)) != len(value)
        or set(value) - set(SCOPES)
        or "read" not in value
        or ("draft" in value and "write" in value)
        or (
            "hidden_write" in value
            and (
                "hidden_read" not in value or not {"draft", "write"}.intersection(value)
            )
        )
    ):
        fail("授权范围无效")
    return value


def grant(s, id, user_id=None):
    g = s.get(AgentGrant, id)
    if (
        not g
        or (user_id and g.userId != user_id)
        or g.revokedAt
        or (g.expiresAt and g.expiresAt <= now())
        or (not g.expiresAt and g.clientId)
        or (g.clientId and g.refreshExpiresAt and g.refreshExpiresAt <= now())
    ):
        fail("Agent 连接已过期或撤销", 403)
    u = s.get(User, g.userId)
    if not u or u.banned or u.mustChangePassword:
        fail("账号已封禁或需要首次改密", 403)
    return g


def bearer(s, request):
    match = re.fullmatch(
        r"Bearer ([A-Za-z0-9_-]{43})", request.headers.get("authorization", "")
    )
    g = one(s, AgentGrant, accessDigest=digest(match[1])) if match else None
    if not g or g.resource != urls()[0]:
        fail("Invalid token", 401)
    try:
        g = grant(s, g.id)
    except HTTPException:
        fail("Expired, revoked or invalid resource token", 401)
    if "read" not in g.scopes:
        fail("Insufficient scope", 403)
    return g


def issue(s, user_id, name, selected, days, client_id=None, authorization_days=30):
    valid_scopes(selected)
    if authorization_days not in DAYS:
        fail("授权期限无效")
    u = s.scalar(select(User).where(User.id == user_id).with_for_update())
    if not u or u.banned or u.mustChangePassword:
        fail("账号已封禁或需要首次改密", 403)
    if u.role == "readonly" and {"draft", "write", "hidden_write"}.intersection(
        selected
    ):
        fail("只读账号只能授予查询权限", 403)
    access = secrets.token_urlsafe(32)
    refresh = secrets.token_urlsafe(32) if client_id else None
    session_id = digest(secrets.token_urlsafe(32))
    expires = now() + timedelta(days=days) if days is not None else None
    refresh_expires = (
        now() + timedelta(days=authorization_days)
        if client_id and authorization_days is not None
        else None
    )
    s.add(
        Session(
            id=session_id,
            userId=user_id,
            expiresAt=(refresh_expires or now() + timedelta(days=30))
            if client_id
            else expires or now() + timedelta(days=1),
        )
    )
    g = AgentGrant(
        userId=user_id,
        name=name,
        clientId=client_id,
        scopes=selected,
        resource=urls()[0],
        accessDigest=digest(access),
        refreshDigest=digest(refresh) if refresh else None,
        expiresAt=expires,
        refreshExpiresAt=refresh_expires,
        sessionId=session_id,
    )
    s.add(g)
    s.flush()
    tokens = dict(access_token=access, token_type="Bearer", scope=" ".join(selected))
    if days is not None:
        tokens["expires_in"] = int(days * 86400)
    if refresh:
        tokens["refresh_token"] = refresh
    return g, tokens


def context(s, g, writing=False):
    session = s.get(Session, g.sessionId)
    if (
        not g.expiresAt
        and not g.clientId
        and (not session or session.expiresAt <= now())
    ):
        if not session:
            session = Session(
                id=g.sessionId, userId=g.userId, expiresAt=now() + timedelta(days=1)
            )
            s.add(session)
        else:
            session.expiresAt = now() + timedelta(days=1)
            session.revealUntil = None
            session.backupDigest = None
            session.backupExpiresAt = None
        s.flush()
    if not session or session.expiresAt <= now():
        fail("连接会话失效，请重新授权", 403)
    return Context(
        g.userId,
        g.sessionId,
        ("hidden_write" if writing else "hidden_read") in g.scopes,
        True,
        g.id,
    )


def pending(s, id):
    a = s.get(AgentAuthorization, id)
    if not a or a.status != "pending" or a.expiresAt <= now():
        fail("授权请求已失效")
    c = s.get(AgentClient, a.clientId)
    p = a.parameters
    return dict(
        id=id,
        name=c.metadata_.get("client_name") if c else None,
        redirectUri=p["redirectUri"],
        scopes=p["scopes"],
        availableScopes=["read", "draft", "write"]
        + [v for v in p["scopes"] if v.startswith("hidden_")],
        resource=p["resource"],
    )


def consent(s, r, id, body):
    if (
        not isinstance(body, dict)
        or set(body) - {"approve", "scopes", "days"}
        or type(body.get("approve")) is not bool
    ):
        fail("授权参数无效")
    pending(s, id)
    a = s.scalar(
        select(AgentAuthorization).where(AgentAuthorization.id == id).with_for_update()
    )
    p = a.parameters
    selected = valid_scopes(body.get("scopes", ["read"]))
    days = body.get("days", 30)
    if days not in DAYS:
        fail("授权期限无效")
    user = s.get(User, r.userId)
    if (
        body["approve"]
        and user.role == "readonly"
        and {"draft", "write", "hidden_write"}.intersection(selected)
    ):
        fail("只读账号只能授予查询权限", 403)
    if any(v.startswith("hidden_") and v not in p["scopes"] for v in selected):
        fail("不能授予客户端未请求的隐藏权限")
    if a.status != "pending" or a.expiresAt <= now():
        fail("授权请求已处理")
    code = secrets.token_urlsafe(32)
    a.userId = r.userId
    a.status = "approved" if body["approve"] else "denied"
    a.codeDigest = digest(code) if body["approve"] else None
    a.parameters = {**p, "scopes": selected, "authorizationDays": days}
    u = urlsplit(p["redirectUri"])
    q = dict(parse_qsl(u.query))
    q["code" if body["approve"] else "error"] = (
        code if body["approve"] else "access_denied"
    )
    if p.get("state"):
        q["state"] = p["state"]
    return {
        "redirect": urlunsplit((u.scheme, u.netloc, u.path, urlencode(q), u.fragment))
    }


class OAuthError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code = code
        self.status = status


def register_client(s, p):
    if p.get("token_endpoint_auth_method") != "none":
        raise OAuthError(
            "invalid_client_metadata",
            "Only public PKCE clients are supported",
        )
    uris = p.get("redirect_uris", [])
    if (
        not isinstance(uris, list)
        or not 1 <= len(uris) <= 10
        or not all(isinstance(uri, str) for uri in uris)
    ):
        raise OAuthError("invalid_client_metadata", "Invalid redirect URIs")
    for value in uris:
        u = urlsplit(value)
        if (
            not u.hostname
            or u.fragment
            or u.username
            or u.password
            or not (
                u.scheme == "https"
                or (
                    u.scheme == "http"
                    and (
                        flag(
                            "NETWORK_ALLOW_HTTP_REDIRECTS",
                            os.getenv("NODE_ENV") != "production",
                        )
                        or u.hostname in ("localhost", "127.0.0.1", "::1")
                    )
                )
            )
        ):
            raise OAuthError(
                "invalid_client_metadata",
                "HTTPS or loopback redirect required",
            )
    if s.scalar(select(func.count()).select_from(AgentClient)) >= 10000:
        raise OAuthError("invalid_client_metadata", "Client registration limit reached")
    name = p.get("client_name", "MCP client")
    if not isinstance(name, str) or not 1 <= len(name) <= 100:
        raise OAuthError("invalid_client_metadata", "Invalid client name")
    c = {
        **p,
        "client_name": name,
        "client_id": str(uuid4()),
        "client_id_issued_at": int(time.time()),
    }
    s.add(AgentClient(id=c["client_id"], metadata_=c))
    return c


def authorize(s, client, resource, p):
    if p.get("resource") != resource:
        raise OAuthError("invalid_target", "WorthPath resource is required")
    if (
        p.get("redirect_uri") not in client.metadata_["redirect_uris"]
        or p.get("response_type") != "code"
    ):
        raise OAuthError("invalid_request", "Invalid redirect or response type")
    if p.get("code_challenge_method") != "S256" or not re.fullmatch(
        "[A-Za-z0-9_-]{43}", p.get("code_challenge", "")
    ):
        raise OAuthError("invalid_request", "S256 PKCE required")
    selected = p.get("scope", "read").split()
    if (
        not selected
        or "read" not in selected
        or len(set(selected)) != len(selected)
        or set(selected) - set(SCOPES)
    ):
        raise OAuthError("invalid_scope", "Unsupported scope")
    params = dict(
        redirectUri=p["redirect_uri"],
        codeChallenge=p["code_challenge"],
        resource=resource,
        scopes=selected,
    )
    if p.get("state"):
        params["state"] = p["state"]
    a = AgentAuthorization(
        clientId=client.id,
        parameters=params,
        expiresAt=now() + timedelta(minutes=10),
    )
    s.add(a)
    s.flush()
    return web_link("agent_authorization", a.id)


def revoke_token(s, client, p):
    g = s.scalar(
        select(AgentGrant)
        .where(
            AgentGrant.clientId == client.id,
            or_(
                AgentGrant.accessDigest == digest(p.get("token", "")),
                AgentGrant.refreshDigest == digest(p.get("token", "")),
            ),
        )
        .with_for_update()
    )
    if g:
        g.revokedAt = now()
    return {}


def exchange_code(s, client, p):
    a = s.scalar(
        select(AgentAuthorization)
        .where(AgentAuthorization.codeDigest == digest(p.get("code", "")))
        .with_for_update()
    )
    if (
        not a
        or a.clientId != client.id
        or a.status != "approved"
        or a.expiresAt <= now()
    ):
        raise OAuthError("invalid_grant", "Invalid authorization code")
    params = a.parameters
    verifier = p.get("code_verifier", "")
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .decode()
        .rstrip("=")
    )
    if (
        not 43 <= len(verifier) <= 128
        or challenge != params["codeChallenge"]
        or p.get("redirect_uri") != params["redirectUri"]
    ):
        raise OAuthError("invalid_grant", "PKCE or redirect mismatch")
    a.status = "used"
    a.codeDigest = None
    _, tokens = issue(
        s,
        a.userId,
        client.metadata_.get("client_name", "MCP client"),
        params["scopes"],
        1 / 24,
        client.id,
        params.get("authorizationDays", 30),
    )
    return tokens


def refresh_token(s, client, p):
    g = s.scalar(
        select(AgentGrant)
        .where(AgentGrant.refreshDigest == digest(p.get("refresh_token", "")))
        .with_for_update()
    )
    if (
        not g
        or g.clientId != client.id
        or g.revokedAt
        or (g.refreshExpiresAt and g.refreshExpiresAt <= now())
    ):
        raise OAuthError("invalid_grant", "Invalid refresh token")
    user = s.get(User, g.userId)
    if not user or user.banned or user.mustChangePassword:
        raise OAuthError("invalid_grant", "Account unavailable")
    selected = p.get("scope", " ".join(g.scopes)).split()
    valid_scopes(selected)
    if set(selected) - set(g.scopes):
        raise OAuthError("invalid_scope", "Scope escalation rejected")
    access = secrets.token_urlsafe(32)
    refresh = secrets.token_urlsafe(32)
    expires = min(now() + timedelta(hours=1), g.refreshExpiresAt or datetime.max)
    g.accessDigest = digest(access)
    g.refreshDigest = digest(refresh)
    g.expiresAt = expires
    g.scopes = selected
    session = s.get(Session, g.sessionId)
    if not session:
        session = Session(id=g.sessionId, userId=g.userId)
        s.add(session)
    session.expiresAt = g.refreshExpiresAt or now() + timedelta(days=30)
    session.revealUntil = None
    session.backupDigest = None
    session.backupExpiresAt = None
    return dict(
        access_token=access,
        refresh_token=refresh,
        token_type="Bearer",
        expires_in=max(0, int((expires - now()).total_seconds())),
        scope=" ".join(selected),
    )


def handle_request(s, path, resource, p):
    if path == "/register":
        return register_client(s, p)
    client = s.get(AgentClient, p["client_id"]) if p.get("client_id") else None
    if not client:
        raise OAuthError("invalid_client", "Invalid client", 401)
    if path == "/authorize":
        return authorize(s, client, resource, p)
    if path == "/revoke":
        return revoke_token(s, client, p)
    if p.get("resource") != resource:
        raise OAuthError("invalid_target", "WorthPath resource is required")
    if p.get("grant_type") == "authorization_code":
        return exchange_code(s, client, p)
    if p.get("grant_type") == "refresh_token":
        return refresh_token(s, client, p)
    raise OAuthError("unsupported_grant_type", "Unsupported grant type")

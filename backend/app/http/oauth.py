"""OAuth transport, discovery and protocol-specific error envelopes."""

import json
import os
import time

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from starlette.concurrency import run_in_threadpool

from .. import database, oauth
from ..config import flag
from .body import read_bytes, read_fields


def _execute(path, resource, fields):
    with database.transaction(write=True) as session:
        return oauth.handle_request(session, path, resource, fields)


def oauth_error(code, message, status=400):
    return JSONResponse({"error": code, "error_description": message}, status)


# OAuth 公共认证端点按来源和路径独立限流，沿用原有网络配置。
_oauth_attempts = {}


def rate_limit(request, path):
    if not flag("NETWORK_RATE_LIMIT_ENABLED", True):
        return False
    current = time.monotonic()
    key = ((request.client.host if request.client else "local"), path)
    count, until = _oauth_attempts.get(key, (0, 0))
    if until < current:
        count = 0
        until = (
            current + int(os.getenv("NETWORK_RATE_LIMIT_WINDOW_MS", "900000")) / 1000
        )
    _oauth_attempts[key] = (count + 1, until)
    if len(_oauth_attempts) > 10000:
        for old in list(_oauth_attempts):
            if _oauth_attempts[old][1] < current:
                _oauth_attempts.pop(old, None)
    return count + 1 > int(os.getenv("MCP_AUTH_RATE_LIMIT_MAX", "100"))


async def protocol(request: Request):
    path = request.url.path
    if path in ("/authorize", "/token", "/revoke", "/register") and rate_limit(
        request, path
    ):
        return oauth_error("rate_limit_exceeded", "尝试过于频繁，请稍后重试", 429)
    resource, issuer, _ = oauth.urls()
    if path.startswith("/.well-known/oauth-protected-resource"):
        return JSONResponse(
            dict(
                resource=resource,
                authorization_servers=[issuer],
                scopes_supported=oauth.SCOPES,
                bearer_methods_supported=["header"],
                resource_name="WorthPath",
            )
        )
    if path == "/.well-known/oauth-authorization-server":
        return JSONResponse(
            dict(
                issuer=issuer,
                authorization_endpoint=issuer + "/authorize",
                token_endpoint=issuer + "/token",
                registration_endpoint=issuer + "/register",
                revocation_endpoint=issuer + "/revoke",
                response_types_supported=["code"],
                grant_types_supported=["authorization_code", "refresh_token"],
                token_endpoint_auth_methods_supported=["none"],
                code_challenge_methods_supported=["S256"],
                scopes_supported=oauth.SCOPES,
            )
        )
    try:
        if path == "/register":
            fields = json.loads(await read_bytes(request))
            if not isinstance(fields, dict):
                raise ValueError
        elif request.method == "GET":
            fields = dict(request.query_params)
        else:
            fields = await read_fields(request)
        result = await run_in_threadpool(_execute, path, resource, fields)
        if path == "/authorize":
            return RedirectResponse(result, 302)
        return JSONResponse(result, 201 if path == "/register" else 200)
    except oauth.OAuthError as error:
        return oauth_error(error.code, str(error), error.status)
    except HTTPException as error:
        return oauth_error("invalid_request", error.detail, error.status_code)
    except (ValueError, KeyError, TypeError, RecursionError):
        return oauth_error("invalid_request", "Invalid OAuth request")

"""Host/origin validation and response security headers; no authentication bypasses."""

import os
from urllib.parse import urlsplit

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from ..config import flag
from ..session_transport import SessionCORS, uses_bearer


def allowed_origin(origin, origins):
    try:
        u = urlsplit(origin or "")
        if u.scheme not in ("http", "https") or u.path or u.query or u.fragment:
            return False
        return origin in origins or (
            "*" in origins
            and flag(
                "NETWORK_ALLOW_WILDCARD_ORIGINS", os.getenv("NODE_ENV") != "production"
            )
        )
    except ValueError:
        return False


async def security(request, call_next, origins):
    hosts = [v.strip().lower() for v in os.getenv("API_ALLOWED_HOSTS", "*").split(",")]
    if "*" not in hosts and request.headers.get("host", "").lower() not in hosts:
        return JSONResponse({"message": "请求 Host 不受信任"}, 403)
    if (
        request.url.path.startswith("/api")
        and not request.url.path.startswith("/api/agent/files/")
        and request.method not in ("GET", "HEAD", "OPTIONS")
        and not uses_bearer(request.headers)
        and not allowed_origin(request.headers.get("origin"), origins)
    ):
        return JSONResponse({"message": "请求来源不受信任"}, 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "no-referrer"
    if flag("NETWORK_HSTS", os.getenv("NODE_ENV") == "production"):
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains"
        )
    return response


def install_security(app: FastAPI, origins: list[str]) -> None:
    app.add_middleware(SessionCORS, origins=origins)

    @app.middleware("http")
    async def configured_security(request, call_next):
        return await security(request, call_next, origins)

"""Choose exactly one session transport and isolate bearer CORS from cookies."""

import re

from starlette.datastructures import Headers
from starlette.middleware.cors import CORSMiddleware

AUTH_MODE_HEADER = "x-worthpath-auth"


def uses_bearer(headers):
    return "authorization" in headers or headers.get(AUTH_MODE_HEADER) == "bearer"


def session_token(request):
    if uses_bearer(request.headers):
        match = re.fullmatch(
            r"Bearer +([a-f0-9]{64})", request.headers.get("authorization", ""), re.I
        )
        return match[1] if match else ""
    return request.cookies.get("wp_session", "")


class SessionCORS:
    def __init__(self, app, origins):
        self.cookie = CORSMiddleware(
            app,
            allow_origins=origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
        self.bearer = CORSMiddleware(
            app,
            allow_origins=["*"],
            allow_methods=["*"],
            allow_headers=["Authorization", "Content-Type", AUTH_MODE_HEADER],
            expose_headers=["Content-Disposition"],
        )

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"].startswith("/api/"):
            headers = Headers(scope=scope)
            preflight = (
                scope["method"] == "OPTIONS"
                and "access-control-request-method" in headers
            )
            if preflight:
                requested = (
                    headers.get("access-control-request-headers", "").lower().split(",")
                )
                if any(
                    header.strip() in ("authorization", AUTH_MODE_HEADER)
                    for header in requested
                ):
                    return await self.bearer(scope, receive, send)
            if uses_bearer(headers):
                return await self.bearer(scope, receive, send)
        return await self.cookie(scope, receive, send)

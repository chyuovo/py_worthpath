"""Synchronous unit of work; authentication, domain dispatch and flush share one transaction."""

from fastapi import Request
from fastapi.responses import Response

from .. import auth, wechat
from ..common import serializable
from ..database import transaction
from .dispatch import dispatch


def execute_request(request, response, body):
    with transaction(
        write=request.method not in ("GET", "HEAD", "OPTIONS")
        or request.url.path == "/api/backup"
    ) as session:
        public = request.url.path in (
            "/api/health",
            "/api/auth/register",
            "/api/auth/login",
            wechat.LOGIN_PATH,
        )
        principal = None if public else auth.context(session, request)
        if principal:
            request.state.user_id = principal.userId
        business_request = request
        if request.method == "HEAD":
            # Express 原 GET 控制器同时接受 HEAD；复制业务视图，保留原始 HTTP 方法供服务器省略响应体。
            business_request = Request({**request.scope, "method": "GET"})
        value = dispatch(session, principal, business_request, response, body)
        session.flush()
        return serializable(value) if not isinstance(value, Response) else value

"""Register the stable route inventory before OAuth/MCP and static hosting."""

from fastapi import FastAPI

from .dispatch import ROUTE_HANDLERS
from .endpoint import endpoint_factory


def install_routes(app: FastAPI) -> None:
    endpoint = endpoint_factory()
    for method, path in ROUTE_HANDLERS:
        app.add_api_route(
            path,
            endpoint,
            methods=[method, "HEAD"] if method == "GET" else [method],
            name=f"{method} {path}",
        )

    # OAuth/MCP 使用 Bearer 验证，不沿用网页 Cookie；必须先匹配各自协议的来源策略。
    from . import agent_files, mcp, oauth

    for path in [
        "/.well-known/oauth-authorization-server",
        "/.well-known/oauth-protected-resource",
        "/.well-known/oauth-protected-resource/mcp",
        "/authorize",
    ]:
        app.add_api_route(
            path, oauth.protocol, methods=["GET"], include_in_schema=False
        )
    for path in ["/register", "/token", "/revoke"]:
        app.add_api_route(
            path, oauth.protocol, methods=["POST"], include_in_schema=False
        )
    app.add_api_route(
        "/mcp",
        mcp.handle,
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"],
        include_in_schema=False,
    )
    app.add_api_route(
        "/api/agent/files/{id}",
        agent_files.handle,
        methods=["GET", "POST", "PUT", "DELETE"],
        include_in_schema=False,
    )

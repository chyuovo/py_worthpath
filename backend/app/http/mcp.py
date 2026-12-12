"""Streamable HTTP adapter. Database sessions never span an await."""

import json
import os
from urllib.parse import urlsplit

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from .. import database, mcp, oauth
from ..common import serializable
from ..config import flag
from ..models import AgentCall
from .body import read_bytes
from .workers import retry_transaction


def _check_origin(request, resource, web):
    origin = request.headers.get("origin")
    allowed = [v.strip() for v in os.getenv("MCP_ALLOWED_ORIGINS", web).split(",")]
    if (
        origin
        and origin not in allowed
        and not ("*" in allowed and flag("NETWORK_ALLOW_WILDCARD_ORIGINS", True))
    ):
        return JSONResponse({"error": "Untrusted origin"}, 403)
    hosts = [
        v.strip().lower()
        for v in os.getenv("MCP_ALLOWED_HOSTS", "").split(",")
        if v.strip()
    ]
    if not hosts:
        host = urlsplit(resource)
        hosts = [host.netloc.lower()]
        if flag("MCP_ALLOW_LOOPBACK_HOSTS", True):
            hosts += [
                "localhost:"
                + str(host.port or (443 if host.scheme == "https" else 80)),
                "127.0.0.1:"
                + str(host.port or (443 if host.scheme == "https" else 80)),
            ]
    if "*" not in hosts and request.headers.get("host", "").lower() not in hosts:
        return JSONResponse({"error": "Untrusted host"}, 403)
    if request.method == "OPTIONS":
        return Response(
            status_code=204,
            headers={
                "Access-Control-Allow-Methods": "POST, GET, DELETE, OPTIONS",
                "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept, MCP-Protocol-Version, MCP-Session-Id",
            },
        )


def _rpc_error(code, message, status=200, call_id=None):
    return JSONResponse(
        {"jsonrpc": "2.0", "id": call_id, "error": {"code": code, "message": message}},
        status,
    )


def _check_protocol(request):
    if request.method != "POST":
        return Response(status_code=405, headers={"Allow": "POST"})
    accept = request.headers.get("accept", "")
    if "application/json" not in accept or "text/event-stream" not in accept:
        return _rpc_error(
            -32000,
            "Not Acceptable: Client must accept both application/json and text/event-stream",
            406,
        )
    if (
        request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        != "application/json"
    ):
        return _rpc_error(
            -32000, "Unsupported Media Type: Content-Type must be application/json", 415
        )
    version = request.headers.get("mcp-protocol-version")
    if version and version not in mcp.SUPPORTED_PROTOCOL_VERSIONS:
        return _rpc_error(-32000, "Unsupported protocol version", 400)


def _authenticate(request):
    with database.transaction() as session:
        return oauth.bearer(session, request).id


def _invoke(grant_id, name, arguments):
    with database.transaction(write=mcp.requires_write(name)) as session:
        grant = oauth.grant(session, grant_id)
        value = serializable(mcp.protocol_call(session, grant, name, arguments))
        session.flush()
        return value


def _audit(grant_id, name, status):
    with database.transaction() as session:
        grant = oauth.grant(session, grant_id)
        session.add(
            AgentCall(
                userId=grant.userId, grantId=grant.id, tool=name[:100], status=status
            )
        )


async def _tool_result(grant_id, name, arguments):
    status = "success"
    try:
        value = await retry_transaction(_invoke, grant_id, name, arguments)
        state = value.get("status") if isinstance(value, dict) else None
        summary = (
            "操作状态：" + state
            if isinstance(state, str) and state
            else "查询或操作已完成"
        )
        return {
            "content": [
                {
                    "type": "text",
                    "text": json.dumps(
                        {"summary": summary, "data": value},
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ),
                }
            ],
            "structuredContent": {"data": value},
        }
    except Exception as e:
        status = "error"
        return {
            "isError": True,
            "content": [
                {
                    "type": "text",
                    "text": e.detail
                    if isinstance(e, HTTPException)
                    else "操作失败，未提交账目变更；请检查参数或稍后重试",
                }
            ],
        }
    finally:
        try:
            await run_in_threadpool(_audit, grant_id, name, status)
        except Exception:
            # Never turn a committed tool result into a retry on audit failure.
            pass


async def handle(request: Request):
    resource, issuer, web = oauth.urls()
    refused = _check_origin(request, resource, web)
    if refused is not None:
        return refused
    try:
        grant_id = await run_in_threadpool(_authenticate, request)
    except HTTPException as e:
        return JSONResponse(
            {"error": "invalid_token", "error_description": e.detail},
            e.status_code,
            headers={
                "WWW-Authenticate": 'Bearer resource_metadata="'
                + issuer
                + '/.well-known/oauth-protected-resource/mcp"'
            },
        )
    refused = _check_protocol(request)
    if refused is not None:
        return refused
    try:
        body = json.loads(await read_bytes(request))
    except (ValueError, RecursionError):
        return _rpc_error(-32700, "Parse error", 400)
    if (
        not isinstance(body, dict)
        or body.get("jsonrpc") != "2.0"
        or not isinstance(body.get("method"), str)
    ):
        return _rpc_error(-32600, "Invalid Request", 400)
    call_id = body.get("id")
    method = body["method"]
    params = body.get("params", {})
    if call_id is None:
        return Response(status_code=202)
    if method in ("initialize", "tools/call") and not isinstance(params, dict):
        return _rpc_error(-32602, "Unknown tool or invalid parameters", call_id=call_id)
    if method == "initialize":
        result = dict(
            protocolVersion=params.get("protocolVersion")
            if params.get("protocolVersion") in mcp.SUPPORTED_PROTOCOL_VERSIONS
            else mcp.LATEST_PROTOCOL_VERSION,
            capabilities={"tools": {"listChanged": True}},
            serverInfo={"name": "WorthPath", "version": "1.0.0"},
            instructions="金额为十进制字符串；业务日期 UTC+8，时间戳 ISO UTC。先 state_get 再写入，所有写入要求幂等键。pending 返回网页入口，用户确认后用 operation_get 查询。只使用稳定 UUID；重名询问用户。",
        )
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": mcp.catalogue()}
    elif method == "tools/call":
        if not isinstance(params.get("name"), str):
            return _rpc_error(
                -32602, "Unknown tool or invalid parameters", call_id=call_id
            )
        result = await _tool_result(
            grant_id, params["name"], params.get("arguments", {})
        )
    else:
        return _rpc_error(-32601, "Method not found", call_id=call_id)
    return JSONResponse({"jsonrpc": "2.0", "id": call_id, "result": result})

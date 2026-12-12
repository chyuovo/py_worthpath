"""One transaction per request, deadlock retries, and agent failure recording."""

import json

from fastapi import Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy.exc import OperationalError
from starlette.concurrency import run_in_threadpool

from .. import wechat
from ..backup.state import cleanup_unclaimed
from .audit import record_submission_failure
from .body import read_body
from .execution import execute_request
from .workers import retry_transaction


def endpoint_factory():
    async def endpoint(request: Request):
        path = request.url.path
        if path == wechat.LOGIN_PATH and request.method in ("GET", "HEAD"):
            return {"enabled": wechat.configuration() is not None}
        body = await read_body(request)
        if path in (wechat.LOGIN_PATH, wechat.CREDENTIALS_PATH):
            body = await run_in_threadpool(wechat.prepare, body, request)

        try:
            return await _run_transaction(request, body)
        finally:
            if isinstance(body, dict) and "_filePath" in body:
                cleanup_unclaimed(body["_filePath"])

    return endpoint


async def _run_transaction(request, body):
    try:
        return await retry_transaction(_attempt, request, body)
    except OperationalError:
        raise
    except Exception as error:
        await run_in_threadpool(record_submission_failure, request, error)
        raise


def _attempt(request, body):
    # Headers and cookies created by a rolled-back transaction must not escape.
    response = JSONResponse(None, status_code=201 if request.method == "POST" else 200)
    result = execute_request(request, response, body)
    if isinstance(result, Response):
        return result
    response.body = json.dumps(
        result, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode()
    response.headers["content-length"] = str(len(response.body))
    return response

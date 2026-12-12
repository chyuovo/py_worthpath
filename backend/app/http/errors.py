"""Keep the existing JSON error/status contract at the HTTP boundary."""

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException


async def http_error(request, e):
    return JSONResponse({"message": e.detail}, e.status_code, headers=e.headers)


async def validation_error(request, e):
    message = "；".join(
        ".".join(str(v) for v in err["loc"])
        + ": "
        + err["msg"].removeprefix("Value error, ")
        for err in e.errors()
    )
    return JSONResponse({"message": message}, 400)


async def integrity_error(request, e):
    return JSONResponse({"message": "数据已存在或已被其他操作更新，请刷新后重试"}, 409)


async def safe_error(request, e):
    return JSONResponse({"message": "服务暂时不可用，请稍后重试"}, 500)


async def value_error(request, e):
    return JSONResponse({"message": str(e) or "请求参数无效"}, 400)


async def routing_error(request, e):
    status = 404 if e.status_code == 405 else e.status_code
    message = (
        ("Cannot " + request.method + " " + request.url.path)
        if e.status_code in (404, 405)
        else e.detail
    )
    return JSONResponse({"message": message}, status)


def install_errors(app: FastAPI) -> None:
    for exception, handler in (
        (HTTPException, http_error),
        (ValidationError, validation_error),
        (RequestValidationError, validation_error),
        (IntegrityError, integrity_error),
        (Exception, safe_error),
        (ValueError, value_error),
        (StarletteHTTPException, routing_error),
    ):
        app.add_exception_handler(exception, handler)

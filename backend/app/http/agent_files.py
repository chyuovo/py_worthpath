"""Agent file requests authenticate independently of browser sessions."""

from fastapi import Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from .. import agent_files, database, icons, oauth
from ..common import fail, serializable
from .body import read_upload


def _authorize(request: Request, data: bytes | None = None):
    with database.transaction() as session:
        grant = oauth.bearer(session, request)
        key = request.path_params["id"]
        ticket = agent_files.ticket(grant, key)
        expected = "POST" if ticket["kind"] == "icon" else "GET"
        if request.method != expected:
            return Response(status_code=405)
        if expected == "GET":
            icon = icons.visible(
                session, oauth.context(session, grant), ticket["iconId"]
            )
            return Response(bytes(icon.data), media_type="image/png")
        if not {"draft", "write"}.intersection(grant.scopes):
            fail("上传需要 draft 或 write 权限", 403)
    if data is not None:
        return JSONResponse(serializable(agent_files.store_upload(grant, key, data)))


async def handle(request: Request):
    result = await run_in_threadpool(_authorize, request)
    if result is not None:
        return result
    # The connection and ticket may expire while the client sends the file.
    upload = await read_upload(request)
    return await run_in_threadpool(_authorize, request, upload["_file"])

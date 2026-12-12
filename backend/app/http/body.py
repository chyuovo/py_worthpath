"""Decode capped request streams before opening a database transaction."""

import json
from uuid import uuid4

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import FormParser, MultiPartException, MultiPartParser

from ..common import fail
from ..config import ROOT

JSON_LIMIT = 8 * 1024 * 1024
ICON_LIMIT = 2 * 1024 * 1024
BACKUP_LIMIT = 512 * 1024 * 1024
FORM_OVERHEAD = 64 * 1024


async def _bounded(request, maximum, message):
    length = request.headers.get("content-length")
    if length is not None:
        if not length.isascii() or not length.isdigit() or len(length) > 20:
            fail("请求长度无效")
        if int(length) > maximum:
            fail(message, 413)
    received = 0
    async for chunk in request.stream():
        received += len(chunk)
        if received > maximum:
            fail(message, 413)
        yield chunk


def _copy_backup(source):
    folder = ROOT / "runtime/imports"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (str(uuid4()) + ".zip")
    size = 0
    try:
        with path.open("xb") as output:
            while chunk := source.read(1024 * 1024):
                size += len(chunk)
                if size > BACKUP_LIMIT:
                    fail("文件过大", 413)
                output.write(chunk)
        return path
    except BaseException:
        path.unlink(missing_ok=True)
        raise


async def read_upload(request, *, backup=False, icon_fields=False):
    if (
        not request.headers.get("content-type", "")
        .lower()
        .startswith("multipart/form-data")
    ):
        fail("上传格式无效")
    limit = BACKUP_LIMIT if backup else ICON_LIMIT
    message = "文件过大" if backup else "图标不能超过 2 MB"
    parser = MultiPartParser(
        request.headers,
        _bounded(request, limit + FORM_OVERHEAD, message),
        max_files=1,
        max_fields=3 if icon_fields else 0,
        max_part_size=FORM_OVERHEAD,
    )
    try:
        form = await parser.parse()
    except MultiPartException:
        fail("上传格式无效")
    try:
        file = form.get("file")
        if not isinstance(file, UploadFile):
            fail("请选择 ZIP 备份文件" if backup else "请选择图标文件")
        if file.size is not None and file.size > limit:
            fail(message, 413)
        if len(form.multi_items()) != len(form) or set(form) - {
            "file",
            "name",
            "shared",
            "confirmed",
        }:
            fail("上传参数无效")
        if backup:
            return {"_filePath": await run_in_threadpool(_copy_backup, file.file)}
        raw = await file.read(limit + 1)
        if len(raw) > limit:
            fail(message, 413)
        return {**{k: v for k, v in form.items() if k != "file"}, "_file": raw}
    finally:
        await form.close()


async def read_fields(request):
    """OAuth uses text fields only. Parse before borrowing a connection."""
    content_type = (
        request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    )
    stream = _bounded(request, JSON_LIMIT, "文件不能超过 8 MB")
    if content_type == "application/x-www-form-urlencoded":
        parser = FormParser(request.headers, stream)
    elif content_type == "multipart/form-data":
        parser = MultiPartParser(request.headers, stream, max_files=0)
    else:
        return {}
    try:
        return dict(await parser.parse())
    except MultiPartException:
        fail("请求参数无效")


async def read_bytes(request):
    raw = bytearray()
    async for chunk in _bounded(request, JSON_LIMIT, "文件不能超过 8 MB"):
        raw.extend(chunk)
    return raw


async def read_body(request):
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return {}
    content_type = (
        request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    )
    if content_type == "multipart/form-data":
        if request.url.path == "/api/backup/upload":
            return await read_upload(request, backup=True)
        if request.url.path == "/api/icons/upload":
            return await read_upload(request, icon_fields=True)
        fail("该接口不支持上传文件")
    raw = await read_bytes(request)
    if not raw:
        return {}
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        fail("JSON 文件或请求格式无效")
    if not isinstance(body, dict) or {"_file", "_filePath"}.intersection(body):
        fail("请求参数无效")
    return body

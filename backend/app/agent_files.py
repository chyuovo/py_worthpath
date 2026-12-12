# MCP 文件票据：短期入口还必须匹配 Bearer 连接，不能通过网页 Cookie 越权。
from datetime import timedelta
from threading import RLock
from uuid import uuid4

from . import icons, oauth
from .common import fail, iso, now

TICKETS = {}
_lock = RLock()


def prune_tickets(all_active=False):
    with _lock:
        current = now()
        for key, entry in list(TICKETS.items()):
            if all_active or entry["expiresAt"] <= current:
                del TICKETS[key]


def issue(s, g, kind, icon_id=None):
    with _lock:
        prune_tickets()
        if (
            len(TICKETS) >= 1000
            or sum(t["userId"] == g.userId for t in TICKETS.values()) >= 20
        ):
            fail("文件请求过多，请等待过期")
        id = str(uuid4())
        expires = now() + timedelta(minutes=10)
        TICKETS[id] = dict(
            userId=g.userId, grantId=g.id, kind=kind, iconId=icon_id, expiresAt=expires
        )
    return dict(
        fileId=id,
        url=oauth.urls()[1] + "/api/agent/files/" + id,
        method="GET" if kind == "image" else "POST",
        headers={"Authorization": "Bearer <your access token>"},
        expiresAt=iso(expires),
        maxBytes=2 * 1024 * 1024,
        format="image/png"
        if kind == "image"
        else "multipart/form-data; field file; image",
    )


def ticket(g, id):
    with _lock:
        entry = TICKETS.get(id)
        t = entry.copy() if entry else None
    if (
        not t
        or t["userId"] != g.userId
        or t["grantId"] != g.id
        or t["expiresAt"] <= now()
    ):
        fail("文件入口已失效或不属于此连接", 403)
    return t


def status(g, id):
    t = ticket(g, id)
    return dict(fileId=id, uploaded=bool(t.get("buffer")), expiresAt=t["expiresAt"])


def publish(s, g, p):
    t = ticket(g, p["fileId"])
    if t["kind"] != "icon" or not t.get("buffer"):
        fail("请先上传图标")
    if p.get("shared") is not False:
        fail("不允许发布共享图标")
    return icons.upload(
        s,
        oauth.context(s, g, True),
        dict(name=p["name"], shared="false", _file=t["buffer"]),
    )


def store_upload(g, id, data):
    with _lock:
        if ticket(g, id)["kind"] != "icon":
            fail("文件入口不支持上传", 405)
        TICKETS[id]["buffer"] = data
        return status(g, id)

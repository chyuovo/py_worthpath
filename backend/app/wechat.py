"""WeChat mini program sign-in and account binding."""

import json
import os
import re
from dataclasses import dataclass, field
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen
from uuid import uuid4

from sqlalchemy import select

from . import auth
from .common import digest, fail
from .models import User, WechatIdentity

LOGIN_PATH = "/api/auth/wechat"
CREDENTIALS_PATH = LOGIN_PATH + "/credentials"
WECHAT_SESSION_URL = "https://api.weixin.qq.com/sns/jscode2session"


@dataclass(frozen=True)
class Login:
    app_id: str
    identity_id: str
    action: str
    username: str = ""
    password: str = field(default="", repr=False)


def configuration():
    app_id = os.getenv("WECHAT_APP_ID", "").strip()
    secret = os.getenv("WECHAT_APP_SECRET", "").strip()
    return (
        (app_id, secret) if re.fullmatch(r"wx[0-9a-f]{16}", app_id) and secret else None
    )


def exchange_code(app_id, secret, code):
    query = urlencode(
        dict(appid=app_id, secret=secret, js_code=code, grant_type="authorization_code")
    )
    try:
        with urlopen(f"{WECHAT_SESSION_URL}?{query}", timeout=5) as response:
            data = json.loads(response.read(16_384))
    except (URLError, OSError, ValueError):
        fail("微信登录暂不可用，请稍后重试", 502)
    if not isinstance(data, dict):
        fail("微信登录暂不可用，请稍后重试", 502)
    error = data.get("errcode", 0)
    if error in (40029, 40163):
        fail("微信登录凭证已失效，请重试")
    if error == 45011:
        fail("尝试过于频繁，请稍后重试", 429)
    open_id = data.get("openid")
    if (
        error != 0
        or not isinstance(open_id, str)
        or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", open_id)
    ):
        fail("微信登录暂不可用，请稍后重试", 502)
    return open_id


def prepare(body, request):
    """Exchange the single-use code once, before the retriable database transaction."""
    config = configuration()
    if config is None:
        fail("微信登录尚未配置，请使用账号密码登录", 503)
    auth.limit(request)
    credentials = request.url.path == CREDENTIALS_PATH
    if not isinstance(body, dict):
        fail("微信登录请求格式无效")
    action = "credentials" if credentials else body.get("action", "login")
    fields = {"code"}
    if not credentials and action in ("bind", "create"):
        fields.add("action")
    name, pw = "", ""
    if action in ("bind", "credentials"):
        fields.update(("username", "password"))
    if action not in ("login", "bind", "create", "credentials") or set(body) != fields:
        fail("微信登录请求格式无效")
    code = body["code"]
    if not isinstance(code, str) or not re.fullmatch(r"[!-~]{1,128}", code):
        fail("微信登录凭证无效")
    if action in ("bind", "credentials"):
        name = auth.username(body["username"])
        pw = auth.password(body["password"], strong=credentials)
    app_id, secret = config
    open_id = exchange_code(app_id, secret, code)
    return Login(app_id, digest(f"{app_id}:{open_id}"), action, name, pw)


def login(s, data, request, response):
    bound = s.get(WechatIdentity, data.identity_id, with_for_update=True)
    if data.action == "bind":
        user = auth.verify_credentials(s, data.username, data.password, lock=True)
        if user.mustChangePassword:
            fail("请先用账号密码登录并修改初始密码，再绑定微信", 403)
        if bound and bound.userId != user.id:
            fail("此微信已绑定其他账号", 409)
        if not bound:
            if s.scalar(
                select(WechatIdentity.id).where(
                    WechatIdentity.userId == user.id,
                    WechatIdentity.appId == data.app_id,
                )
            ):
                fail("此账号已绑定其他微信", 409)
            s.add(
                WechatIdentity(id=data.identity_id, appId=data.app_id, userId=user.id)
            )
    elif bound:
        user = s.get(User, bound.userId, with_for_update=True)
        if user.banned:
            fail("账号已被封禁", 403)
    elif data.action == "create":
        # WeChat-only accounts have no password until the user adds one in settings.
        user = User(username="微信用户-" + uuid4().hex, passwordHash="", role="user")
        s.add(user)
        s.flush()
        s.add(WechatIdentity(id=data.identity_id, appId=data.app_id, userId=user.id))
    else:
        response.status_code = 200
        return {"needsAccount": True}
    s.flush()
    return auth.signed_in(s, user, request, response)


def set_credentials(s, principal, data, request, response):
    bound = s.get(WechatIdentity, data.identity_id, with_for_update=True)
    if not bound or bound.userId != principal.userId:
        fail("请使用当前账号绑定的微信验证身份", 403)
    user = s.get(User, principal.userId, with_for_update=True)
    if user.banned:
        fail("账号已被封禁", 403)
    if user.passwordHash:
        fail("当前账号已设置密码，请使用修改密码功能", 409)
    if s.scalar(
        select(User.id).where(User.username == data.username, User.id != user.id)
    ):
        fail("账号已存在", 409)
    user.username = data.username
    user.passwordHash = auth.hash_password(data.password)
    return {"ok": True, **auth.rotate_sessions(s, user, request, response)}

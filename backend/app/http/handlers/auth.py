from ... import auth, wechat
from ...common import now
from ...models import Session


def dispatch(s, r, request, response, body):
    """Adapt existing HTTP route parameters to the domain service."""
    path = request.scope["route"].path
    if path == "/api/health":
        return {"status": "ok"}
    if path == "/api/auth/register":
        return auth.register(s, body, request, response)
    if path == "/api/auth/login":
        return auth.login(s, body, request, response)
    if path == wechat.LOGIN_PATH:
        return wechat.login(s, body, request, response)
    if path == wechat.CREDENTIALS_PATH:
        return wechat.set_credentials(s, r, body, request, response)
    if path == "/api/auth/logout":
        return auth.logout(s, request, response)
    if path == "/api/auth/me":
        return auth.profile(s, r)
    if path == "/api/auth/credentials":
        return auth.change_credentials(s, r, body, request, response)
    if path == "/api/auth/reveal":
        return auth.reveal(s, r, body, request)
    if path == "/api/auth/lock":
        s.get(Session, r.sessionId).revealUntil = None
        return {"ok": True}
    if path == "/api/auth/activity":
        s.get(Session, r.sessionId).lastActivity = now()
        return {"ok": True}
    return NotImplemented

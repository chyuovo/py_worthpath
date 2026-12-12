"""Validate deployment policy and manage background workers for one application lifetime."""

import os
from contextlib import asynccontextmanager

from .. import auth
from ..config import flag
from ..database import transaction


@asynccontextmanager
async def lifespan(application):
    import asyncio

    from ..maintenance import prune
    from ..maintenance import run as maintain
    from ..quotes import hourly

    production = os.getenv("NODE_ENV") == "production"
    if not os.getenv("DATABASE_URL") or not os.getenv("WEB_ORIGIN"):
        raise RuntimeError("Missing local environment configuration")
    if "*" in os.getenv("WEB_ORIGIN", "").split(",") and not flag(
        "NETWORK_ALLOW_WILDCARD_ORIGINS", not production
    ):
        raise RuntimeError("Explicit web origin required")
    if flag("NETWORK_REQUIRE_SECURE_COOKIE", production) and not flag(
        "COOKIE_SECURE", production
    ):
        raise RuntimeError("Secure cookies required")
    same_site = os.getenv("COOKIE_SAME_SITE", "strict")
    if same_site not in ("strict", "lax", "none") or (
        same_site == "none" and not flag("COOKIE_SECURE", production)
    ):
        raise RuntimeError("Invalid cookie policy")
    with transaction(write=True) as session:
        auth.bootstrap(session)
    prune()
    task = asyncio.create_task(hourly())
    cleaner = asyncio.create_task(maintain())
    try:
        yield
    finally:
        task.cancel()
        cleaner.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        try:
            await cleaner
        except asyncio.CancelledError:
            pass
        prune(True)

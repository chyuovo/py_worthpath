"""Run complete database units of work without blocking the ASGI event loop."""

import asyncio
from collections.abc import Callable
from typing import ParamSpec, TypeVar

from sqlalchemy.exc import OperationalError
from starlette.concurrency import run_in_threadpool

P = ParamSpec("P")
T = TypeVar("T")


async def retry_transaction(
    action: Callable[P, T], *args: P.args, **kwargs: P.kwargs
) -> T:
    """Retry only locks which forced a rollback. Every attempt opens a new session."""
    for delay in (0.02, 0.04, 0.08):
        try:
            return await run_in_threadpool(action, *args, **kwargs)
        except OperationalError as error:
            if getattr(error.orig, "args", ())[:1] not in ((1205,), (1213,)):
                raise
            await asyncio.sleep(delay)
    return await run_in_threadpool(action, *args, **kwargs)

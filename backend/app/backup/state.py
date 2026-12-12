"""Single-process backup previews with ownership tied to a committed transaction."""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from threading import Lock
from uuid import uuid4

from sqlalchemy import event

from ..common import fail, now

_lock = Lock()
_log = logging.getLogger(__name__)


@dataclass(slots=True)
class Upload:
    user_id: str
    session_id: str
    path: Path
    expires: datetime
    restoring: bool = False


uploads: dict[str, Upload] = {}


def _unlink(path: Path):
    try:
        path.unlink(missing_ok=True)
    except OSError:
        # A cleanup failure must not turn a committed restore into a failed response.
        _log.warning("Temporary backup cleanup deferred until maintenance")


def cleanup_unclaimed(path: Path):
    with _lock:
        if not any(entry.path == path for entry in uploads.values()):
            _unlink(path)


def _expire_locked(*, user_id=None, all_active=False):
    timestamp = now()
    for token, entry in list(uploads.items()):
        if all_active or entry.expires <= timestamp or entry.user_id == user_id:
            if entry.restoring:
                entry.expires = timestamp
            else:
                uploads.pop(token)
                _unlink(entry.path)


def prune_uploads(all_active=False):
    with _lock:
        _expire_locked(all_active=all_active)


def _when_finished(session, commit, release=None):
    # Attach to the current outer transaction only. Savepoint commits and
    # subsequent transactions on the same Session must not publish old data.
    transaction = session.get_transaction()

    @event.listens_for(session, "after_commit")
    def committed(active):
        if (
            active.get_transaction() is transaction
            and not active.in_nested_transaction()
        ):
            commit()

    if release:

        @event.listens_for(session, "after_transaction_end")
        def finished(_session, ended):
            if ended is transaction:
                release()


def stage(session, principal, path: Path) -> str:
    """Publish only after a successful commit. A retry keeps its original file."""
    token = str(uuid4())
    user_id, session_id = principal.userId, principal.sessionId

    def publish():
        with _lock:
            _expire_locked(user_id=user_id)
            uploads[token] = Upload(
                user_id, session_id, path, now() + timedelta(minutes=15)
            )

    _when_finished(session, publish)
    return token


def claim(session, principal, token: str) -> Path:
    """Allow exactly one active restore. A rolled-back transaction can retry."""
    with _lock:
        entry = uploads.get(token) if isinstance(token, str) else None
        if (
            not entry
            or entry.user_id != principal.userId
            or entry.session_id != principal.sessionId
            or entry.expires <= now()
        ):
            fail("导入预览已失效，请重新选择备份")
        if entry.restoring:
            fail("备份正在恢复，请勿重复提交", 409)
        entry.restoring = True

    def consume():
        with _lock:
            uploads.pop(token, None)
            _unlink(entry.path)

    def release():
        with _lock:
            entry.restoring = False

    _when_finished(session, consume, release)
    return entry.path

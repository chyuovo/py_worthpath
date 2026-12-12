"""Check actual SQLAlchemy transaction hooks without opening a database connection."""

from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.backup import state


@pytest.fixture
def owner(monkeypatch):
    monkeypatch.setattr(state, "uploads", {})
    return SimpleNamespace(userId="owner", sessionId="session")


def test_rollback_never_publishes_or_replaces_preview(tmp_path, owner):
    path = tmp_path / "upload.zip"
    path.write_bytes(b"preview")
    with Session() as session:
        with session.begin():
            token = state.stage(session, owner, path)
            assert not state.uploads
        state.cleanup_unclaimed(path)
        assert path.exists() and token in state.uploads
        other = tmp_path / "other.zip"
        other.write_bytes(b"retry")
        with pytest.raises(RuntimeError), session.begin():
            state.stage(session, owner, other)
            raise RuntimeError("rollback")
        state.cleanup_unclaimed(other)
        with session.begin():
            pass
        assert not other.exists()
        assert path.exists() and list(state.uploads) == [token]
        state.prune_uploads(True)
        assert not path.exists() and not state.uploads


def test_claim_is_exclusive_and_retryable_until_commit(tmp_path, owner):
    path = tmp_path / "upload.zip"
    path.write_bytes(b"preview")
    with Session() as session, Session() as second:
        with session.begin():
            token = state.stage(session, owner, path)
        with pytest.raises(RuntimeError), session.begin():
            assert state.claim(session, owner, token) == path
            with pytest.raises(HTTPException) as error, second.begin():
                state.claim(second, owner, token)
            assert error.value.status_code == 409
            raise RuntimeError("deadlock")
        with session.begin():
            pass
        assert path.exists()
        for principal in [
            SimpleNamespace(userId="other", sessionId="session"),
            SimpleNamespace(userId="owner", sessionId="another"),
        ]:
            with pytest.raises(HTTPException), second.begin():
                state.claim(second, principal, token)
        with second.begin():
            assert state.claim(second, owner, token).read_bytes() == b"preview"
            state.prune_uploads(True)
            assert path.exists()
        assert not path.exists() and not state.uploads
        with pytest.raises(HTTPException), second.begin():
            state.claim(second, owner, token)


def test_nested_commit_never_publishes_before_outer_commit(tmp_path, owner):
    path = tmp_path / "upload.zip"
    path.write_bytes(b"preview")
    with Session() as session, session.begin():
        token = state.stage(session, owner, path)
        with session.begin_nested():
            pass
        assert token not in state.uploads
    assert token in state.uploads
    state.prune_uploads(True)

"""Shared SQLAlchemy registry and millisecond UTC defaults. Never create tables here."""

from datetime import UTC, datetime

from sqlalchemy.orm import declarative_base

Base = declarative_base()


def utcnow():
    value = datetime.now(UTC).replace(tzinfo=None)
    return value.replace(microsecond=value.microsecond // 1000 * 1000)

"""Business-day filters and descending (effectiveDate, unique key) ledger pages."""

import base64
import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import and_, or_

from .common import business_date, fail, iso
from .schemas import check_day


def offset_page(query, error="分页参数无效") -> tuple[int, int]:
    try:
        offset = int(query.get("offset", 0))
        limit = int(query.get("limit", 50))
        if offset < 0 or not 1 <= limit <= 100:
            raise ValueError
        return offset, limit
    except (ValueError, TypeError):
        fail(error)


def _encode_cursor(time: datetime, key: str | int) -> str:
    payload = json.dumps({"time": iso(time), "key": str(key)}, separators=(",", ":"))
    return base64.urlsafe_b64encode(payload.encode()).decode().rstrip("=")


def _decode_cursor(raw: str) -> tuple[datetime, str]:
    if not isinstance(raw, str) or len(raw) > 512:
        raise ValueError
    data = base64.b64decode(raw + "=" * (-len(raw) % 4), altchars=b"-_", validate=True)
    cursor = json.loads(data)
    if not isinstance(cursor, dict) or set(cursor) != {"time", "key"}:
        raise ValueError
    stamp, key = cursor["time"], cursor["key"]
    if (
        not isinstance(stamp, str)
        or not stamp.endswith("Z")
        or not isinstance(key, str)
    ):
        raise ValueError
    # Both MySQL timestamp columns have millisecond precision and store UTC.
    time = datetime.fromisoformat(stamp).replace(tzinfo=None)
    if iso(time) != stamp or not 1 <= len(key) <= 64:
        raise ValueError
    return time, key


def _uuid(value: str) -> str:
    if not isinstance(value, str) or str(UUID(value)) != value.lower():
        raise ValueError
    return value


@dataclass(frozen=True, slots=True)
class LedgerPage:
    limit: int
    position_id: str | None
    start: datetime | None
    stop: datetime | None
    cursor: tuple[datetime, str] | None

    @classmethod
    def parse(cls, query: dict) -> "LedgerPage":
        if set(query) - {"limit", "cursor", "positionId", "from", "to"}:
            fail("分页参数无效")
        try:
            raw = query.get("limit", 50)
            if not re.fullmatch(r"[0-9]{1,3}", str(raw)) or not 1 <= int(raw) <= 100:
                raise ValueError
            position_id = (
                _uuid(query["positionId"])
                if query.get("positionId", "") != ""
                else None
            )
            start = business_date(check_day(query["from"])) if "from" in query else None
            stop = (
                business_date(check_day(query["to"])) + timedelta(days=1)
                if "to" in query
                else None
            )
            if start and stop and start >= stop:
                fail("开始日期不能晚于结束日期")
            cursor = (
                _decode_cursor(query["cursor"])
                if query.get("cursor", "") != ""
                else None
            )
            return cls(int(raw), position_id, start, stop, cursor)
        except (ValueError, TypeError, OverflowError):
            fail("分页参数无效")

    def fetch(self, session, stmt, key, serialize, revealed: bool) -> dict:
        """The first selected entity owns effectiveDate and the unique sort key."""
        time = key.class_.effectiveDate
        if self.start:
            stmt = stmt.where(time >= self.start)
        if self.stop:
            stmt = stmt.where(time < self.stop)
        if self.cursor:
            stamp, value = self.cursor
            try:
                if key.type.python_type is int:
                    if (
                        not value.isascii()
                        or not value.isdecimal()
                        or not 1 <= int(value) <= 2**31 - 1
                    ):
                        raise ValueError
                    value = int(value)
                else:
                    value = _uuid(value)
            except ValueError:
                fail("分页游标无效")
            stmt = stmt.where(or_(time < stamp, and_(time == stamp, key < value)))
        rows = session.execute(
            stmt.order_by(time.desc(), key.desc()).limit(self.limit + 1)
        ).all()
        next_cursor = None
        if len(rows) > self.limit:
            last = rows[self.limit - 1][0]
            next_cursor = _encode_cursor(last.effectiveDate, getattr(last, key.key))
        return {
            "items": [serialize(*row) for row in rows[: self.limit]],
            "nextCursor": next_cursor,
            "revealed": revealed,
        }

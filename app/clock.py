"""Site clock. Naive datetimes in site-local time. Tests (and video replay) can freeze/advance it."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.settings import S

_frozen: datetime | None = None
_offset = timedelta(0)


def _tz() -> timezone:
    off = str(S("tz_offset", "+05:30"))
    sign = -1 if off.startswith("-") else 1
    h, m = off.lstrip("+-").split(":")
    return timezone(sign * timedelta(hours=int(h), minutes=int(m)))


TZ = _tz()


def now() -> datetime:
    if _frozen is not None:
        return _frozen
    return datetime.now(TZ).replace(tzinfo=None) + _offset


def freeze(at: datetime | None = None) -> datetime:
    global _frozen
    _frozen = at or datetime.now(TZ).replace(tzinfo=None, microsecond=0)
    return _frozen


def advance(**kw: float) -> datetime:
    global _frozen, _offset
    if _frozen is not None:
        _frozen = _frozen + timedelta(**kw)
        return _frozen
    _offset += timedelta(**kw)
    return now()


def unfreeze() -> None:
    global _frozen, _offset
    _frozen = None
    _offset = timedelta(0)


def iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=TZ).isoformat(timespec="seconds")


def hhmm(dt: datetime | None) -> str:
    return dt.strftime("%H:%M") if dt else "--:--"

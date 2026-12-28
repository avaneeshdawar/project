"""Virtual clock for deadlines, stale-case warnings, and demo time-skipping.

Every SLA target date, waiting period, and overdue check calls now_utc(db)
instead of datetime.now() directly so "Skip ahead 24 hours" affects everything.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session


SETTING_KEY = "demo_clock_offset_hours"


def _get_offset_hours(db: Session | None) -> float:
    if db is None:
        return 0.0
    from app.models import Setting  # local import avoids cycle
    row = db.get(Setting, SETTING_KEY)
    if not row:
        return 0.0
    try:
        return float(row.value)
    except (TypeError, ValueError):
        return 0.0


def now_utc(db: Session | None = None) -> datetime:
    """Return current UTC datetime adjusted by the demo clock offset."""
    offset = _get_offset_hours(db)
    return datetime.now(timezone.utc) + timedelta(hours=offset)


def get_offset_hours(db: Session) -> float:
    return _get_offset_hours(db)


def advance_hours(db: Session, hours: float = 24.0) -> float:
    from app.models import Setting
    current = _get_offset_hours(db)
    new_val = current + float(hours)
    row = db.get(Setting, SETTING_KEY)
    if row:
        row.value = str(new_val)
    else:
        db.add(Setting(key=SETTING_KEY, value=str(new_val)))
    db.commit()
    return new_val


def reset_clock(db: Session) -> None:
    from app.models import Setting
    row = db.get(Setting, SETTING_KEY)
    if row:
        row.value = "0"
        db.commit()


def ensure_utc(dt: datetime | None) -> datetime | None:
    """Ensure a datetime loaded from DB (PostgreSQL or SQLite) is timezone-aware UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)

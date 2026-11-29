"""When the results scraper sweeps, and when a game is due (EVENTS-020,
ADR 0047 decision 5).

The PC's Task Scheduler starts a sweep every 30 minutes around the clock;
this module decides whether that instant is inside a sweep window. A window
belongs to its start day D: from 21:30 ET (D Monday to Friday) or 15:00 ET
(D Saturday or Sunday) to 02:00 ET on D+1. The instant is converted to ET
with zoneinfo and compared on wall times, so the spring-forward night (02:00
never happens) and the fall-back night (01:00-02:00 twice) need no special
case. `due_at` is a game's tip-off plus three hours of elapsed time, added in
UTC: adding a timedelta to an aware ET datetime is wall-clock arithmetic and
would be an hour off on the fall-back night.

Every instant here is aware; a naive one is a ValueError.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.results.ids import ScheduleRow

ET = ZoneInfo("America/New_York")

_WEEKDAY_OPENS = time(21, 30)
_WEEKEND_OPENS = time(15, 0)
_CLOSES = time(2, 0)
_SATURDAY = 5
_DUE_AFTER = timedelta(hours=3)


def to_et(now: datetime) -> datetime:
    """An aware instant as ET; a naive one raises ValueError."""
    if now.utcoffset() is None:
        raise ValueError(f"{now.isoformat()} is a naive datetime; an aware instant is required")
    return now.astimezone(ET)


def _opens(day: date) -> time:
    return _WEEKEND_OPENS if day.weekday() >= _SATURDAY else _WEEKDAY_OPENS


def window_day(now: datetime) -> date | None:
    """The day whose sweep window holds `now`, or None outside every window."""
    local = to_et(now)
    day, wall = local.date(), local.time()
    if wall <= _CLOSES:
        return day - timedelta(days=1)
    if wall >= _opens(day):
        return day
    return None


def due_at(row: ScheduleRow) -> datetime:
    """The UTC instant a game is due: its tip-off plus three elapsed hours,
    or its date's window start when the tip-off time is not set."""
    if row.time_tbd:
        day = row.tip_off.date()
        return datetime.combine(day, _opens(day), tzinfo=ET).astimezone(UTC)
    return row.tip_off.replace(tzinfo=ET).astimezone(UTC) + _DUE_AFTER

"""app.results.window: the ET sweep window and when a game is due
(EVENTS-020, .ai/tasks/EVENTS-020/task.json).

`window_day(now)` takes an aware instant, converts it to America/New_York
with zoneinfo and compares wall times: D when the ET wall time is on D at or
after 21:30 (D Monday to Friday) or 15:00 (D Saturday or Sunday), or on D+1
at or before 02:00; otherwise None. `due_at(row)` is the tip-off localized
to ET, converted to UTC, plus 3 hours of elapsed time; a `time_tbd` row is
due at its date's window start. Every instant here is a UTC instant; the
clock is never frozen.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from app.results.window import ET, due_at, window_day
from tests.results.support import schedule_row


def _utc(text: str) -> datetime:
    """ "2027-01-14T02:29" -> that instant in UTC."""
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def test_et_is_new_york() -> None:
    assert str(ET) == "America/New_York"


# ------------------------------------------------------------------ window_day


@pytest.mark.parametrize(
    ("instant", "expected"),
    [
        # Wednesday 21:29 and 21:30 EST.
        ("2027-01-14T02:29", None),
        ("2027-01-14T02:30", date(2027, 1, 13)),
        # Thursday 02:00 and 02:30 EST belong to (and close) Wednesday's window.
        ("2027-01-14T07:00", date(2027, 1, 13)),
        ("2027-01-14T07:30", None),
        # Friday 15:00 EST: a weekday opens at 21:30.
        ("2027-01-15T20:00", None),
        # Saturday 14:30 and 15:00 EST.
        ("2027-01-16T19:30", None),
        ("2027-01-16T20:00", date(2027, 1, 16)),
        # Saturday 00:30 EST belongs to Friday's weekday window.
        ("2027-01-16T05:30", date(2027, 1, 15)),
        # Monday 01:30 EST belongs to Sunday's weekend window.
        ("2027-01-18T06:30", date(2027, 1, 17)),
    ],
)
def test_window_day_in_winter(instant: str, expected: date | None) -> None:
    assert window_day(_utc(instant)) == expected


@pytest.mark.parametrize(
    ("instant", "expected"),
    [
        # Spring forward, Sunday 2027-03-14: 01:30 EST is in Saturday's window;
        # 07:00Z is 03:00 EDT, after 02:00 (02:00 never happens), so out.
        ("2027-03-14T06:30", date(2027, 3, 13)),
        ("2027-03-14T07:00", None),
        # Fall back, Sunday 2027-11-07: 01:30 EDT, 01:30 EST (the repeated
        # hour) and 02:00 EST are all Saturday's; 02:30 EST is out.
        ("2027-11-07T05:30", date(2027, 11, 6)),
        ("2027-11-07T06:30", date(2027, 11, 6)),
        ("2027-11-07T07:00", date(2027, 11, 6)),
        ("2027-11-07T07:30", None),
    ],
)
def test_window_day_across_dst(instant: str, expected: date | None) -> None:
    assert window_day(_utc(instant)) == expected


def test_window_day_accepts_any_aware_offset() -> None:
    """The same instant written in another offset gives the same day."""
    plus_two = datetime.fromisoformat("2027-01-14T04:30+02:00")
    assert window_day(plus_two) == date(2027, 1, 13)


def test_window_day_rejects_a_naive_instant() -> None:
    with pytest.raises(ValueError):
        window_day(datetime(2027, 1, 14, 2, 30))


def _sweeps_in_window(day: date) -> int:
    """Every :00 and :30 UTC instant from noon UTC on `day` to noon UTC the
    next day (which covers the whole window) whose window day is `day`."""
    start = datetime(day.year, day.month, day.day, 12, 0, tzinfo=UTC)
    instants = (start + timedelta(minutes=30 * n) for n in range(49))
    return sum(1 for instant in instants if window_day(instant) == day)


@pytest.mark.parametrize(
    ("day", "sweeps"),
    [
        # Saturday, spring forward: 15:00 EST to 01:30 EST (02:00 never happens).
        (date(2027, 3, 13), 22),
        # Saturday, fall back: 15:00 EDT to 02:00 EST, 01:00-02:00 twice.
        (date(2027, 11, 6), 25),
        # An ordinary winter Saturday: 15:00 to 02:00 EST.
        (date(2027, 11, 13), 23),
    ],
)
def test_sweep_counts_across_dst(day: date, sweeps: int) -> None:
    assert _sweeps_in_window(day) == sweeps


# ---------------------------------------------------------------------- due_at


def test_due_at_is_an_aware_utc_instant() -> None:
    due = due_at(schedule_row(nba_game_id=22600010, tip_off=datetime(2027, 1, 13, 19, 30)))
    assert due.utcoffset() == timedelta(0)
    # 19:30 EST is 00:30Z; three hours later.
    assert due == _utc("2027-01-14T03:30")


def test_due_at_adds_elapsed_time_on_the_fall_back_night() -> None:
    """23:30 EDT is 03:30Z; three elapsed hours is 06:30Z (01:30 EST, the
    second one), not the wall clock's 02:30 EST (07:30Z)."""
    row = schedule_row(nba_game_id=22700010, tip_off=datetime(2027, 11, 6, 23, 30))
    due = due_at(row)
    assert due == _utc("2027-11-07T06:30")
    assert due != _utc("2027-11-07T07:30")


def test_due_at_on_the_spring_forward_night_is_outside_the_window() -> None:
    """23:30 EST is 04:30Z; due at 07:30Z (03:30 EDT), which no sweep of
    that night's window reaches: only the next day's recheck can try it."""
    due = due_at(schedule_row(nba_game_id=22600900, tip_off=datetime(2027, 3, 13, 23, 30)))
    assert due == _utc("2027-03-14T07:30")
    assert window_day(due) is None


@pytest.mark.parametrize(
    ("tip_off", "expected"),
    [
        # Wednesday: the weekday window opens at 21:30 EST (02:30Z next day).
        (datetime(2027, 1, 13, 0, 0), "2027-01-14T02:30"),
        # Saturday: the weekend window opens at 15:00 EST (20:00Z).
        (datetime(2027, 1, 16, 0, 0), "2027-01-16T20:00"),
        # Saturday in daylight time: 15:00 EDT is 19:00Z.
        (datetime(2027, 11, 6, 0, 0), "2027-11-06T19:00"),
    ],
)
def test_time_tbd_row_is_due_at_its_dates_window_start(tip_off: datetime, expected: str) -> None:
    game_id = 22700020 if tip_off.year == 2027 and tip_off.month >= 10 else 22600020
    row = schedule_row(nba_game_id=game_id, tip_off=tip_off, time_tbd=True)
    assert due_at(row) == _utc(expected)

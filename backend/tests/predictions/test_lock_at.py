"""PREDICTIONS-003: app.predictions.service.lock_at(game), the tip-off lock.

It takes any of EVENTS-023's FinalOutcome, ScheduledOutcome or UpcomingGame
and returns the game's starts_at as an aware UTC datetime; a time-TBD game
locks at 00:00 US Eastern on its date (ADR 0039 item 2). The inputs are built
the way app.events.service builds them: starts_at = eastern_instant(date).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.events.service import (
    FinalOutcome,
    ScheduledOutcome,
    TeamRef,
    UpcomingGame,
    eastern_instant,
)
from app.predictions.service import lock_at

_HOME = TeamRef(id=1, name="Celtics", abbreviation="BOS")
_AWAY = TeamRef(id=2, name="Knicks", abbreviation="NYK")

# (naive Eastern date, time_tbd, season, expected lock)
_PINNED = [
    (datetime(2027, 3, 14, 19, 30), False, "2026-27", datetime(2027, 3, 14, 23, 30, tzinfo=UTC)),
    (datetime(2027, 3, 14), True, "2026-27", datetime(2027, 3, 14, 5, 0, tzinfo=UTC)),
    (datetime(2027, 11, 7, 19, 30), False, "2027-28", datetime(2027, 11, 8, 0, 30, tzinfo=UTC)),
    (datetime(2027, 11, 7), True, "2027-28", datetime(2027, 11, 7, 4, 0, tzinfo=UTC)),
]
_IDS = ["2027-03-14_evening", "2027-03-14_tbd", "2027-11-07_evening", "2027-11-07_tbd"]


def _final(day: datetime, time_tbd: bool, season: str):
    return FinalOutcome(
        nba_game_id=22600001,
        season=season,
        game_type="regular",
        date=day,
        starts_at=eastern_instant(day),
        home_team=_HOME,
        away_team=_AWAY,
        home_score=110,
        away_score=101,
    )


def _scheduled(day: datetime, time_tbd: bool, season: str):
    return ScheduledOutcome(
        nba_game_id=22600001,
        season=season,
        game_type="regular",
        date=day,
        starts_at=eastern_instant(day),
        time_tbd=time_tbd,
        home_team=_HOME,
        away_team=_AWAY,
    )


def _upcoming(day: datetime, time_tbd: bool, season: str):
    return UpcomingGame(
        nba_game_id=22600001,
        season=season,
        date=day,
        time_tbd=time_tbd,
        game_type="regular",
        starts_at=eastern_instant(day),
        home_team_id=1,
        away_team_id=2,
    )


@pytest.mark.parametrize(
    "build", [_final, _scheduled, _upcoming], ids=["final", "scheduled", "upcoming"]
)
@pytest.mark.parametrize(("day", "time_tbd", "season", "expected"), _PINNED, ids=_IDS)
def test_lock_at_is_the_pinned_utc_instant(build, day, time_tbd, season, expected):
    result = lock_at(build(day, time_tbd, season))
    assert result == expected
    assert result.tzinfo is not None
    assert result.utcoffset() == timedelta(0)


def test_a_scheduled_game_with_an_undecided_team_still_has_a_lock():
    game = ScheduledOutcome(
        nba_game_id=22600002,
        season="2026-27",
        game_type="cup-final",
        date=datetime(2027, 3, 14),
        starts_at=eastern_instant(datetime(2027, 3, 14)),
        time_tbd=True,
        home_team=None,
        away_team=None,
    )
    assert lock_at(game) == datetime(2027, 3, 14, 5, 0, tzinfo=UTC)

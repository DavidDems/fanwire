"""app.results.compare: the shadow compare (EVENTS-022,
.ai/tasks/EVENTS-022/task.json).

`compare(store, sweep_log, schedule, season) -> CompareReport` is pure: it
reads the raw store, the sweeps.jsonl at `sweep_log` and the app's
`GET /events/seasons/{season}/schedule` body (a ScheduleOut as JSON),
nothing else.

The CompareReport attributes pinned here: `games_compared`,
`awaiting_kaggle`, `game_days` (ints), `mismatches`, `missing`, `late`
(sequences of items with `nba_game_id`; a late item also has `sweeps`, its
lateness), `restart` (the latest failure's time, an aware datetime, or
None) and `proven` (bool).

Every store, log and response is synthetic (support.ShadowWorld); each
response is validated against app.events.schemas.ScheduleOut, so the fake
cannot drift from the route.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest

from app.events.schemas import ScheduleOut
from app.results.compare import compare
from tests.results.support import SEASON, ShadowWorld

SAT = date(2027, 1, 16)
SUN = date(2027, 1, 17)
G1, G2, G3, G4, G5, G6 = 22600101, 22600102, 22600103, 22600104, 22600105, 22600106


def _run(world: ShadowWorld) -> Any:
    schedule = world.schedule()
    ScheduleOut.model_validate(schedule)
    return compare(world.store, world.sweep_log(), schedule, SEASON)


def _ids(items: Any) -> list[int]:
    return sorted(item.nba_game_id for item in items)


def _utc(text: str) -> datetime:
    return datetime.fromisoformat(text).astimezone(UTC)


@pytest.fixture
def world(tmp_path: Path) -> ShadowWorld:
    return ShadowWorld(tmp_path / "data")


def _seen_then_written(world: ShadowWorld, game: int, day: date = SAT, **teams: Any) -> None:
    world.store_game(game, day, **teams)
    world.line("2027-01-17T03:00:00Z", day, seen=[game])
    world.line("2027-01-17T03:30:00Z", day, written=[game])


# ------------------------------------------------------------------ matching


def test_a_matching_final_game_is_compared_with_no_failure(world: ShadowWorld) -> None:
    _seen_then_written(world, G1)
    world.app_final(G1, SAT)

    report = _run(world)

    assert report.games_compared == 1
    assert report.awaiting_kaggle == 0
    assert report.game_days == 1
    assert list(report.mismatches) == []
    assert list(report.missing) == []
    assert list(report.late) == []
    assert report.restart is None


@pytest.mark.parametrize(
    "app",
    [
        {"home_score": 121},
        {"away_score": 114},
        {"home": "LAL"},
        {"away": "MIA"},
        {"home": "NYK", "away": "BOS"},
        {"home": "NYK", "away": "BOS", "home_score": 115, "away_score": 120},
    ],
    ids=["home-score", "away-score", "home-team", "away-team", "swapped", "swapped-scores"],
)
def test_a_score_or_team_difference_is_a_mismatch(world: ShadowWorld, app: dict[str, Any]) -> None:
    _seen_then_written(world, G1)  # stored BOS 120, NYK 115
    world.app_final(G1, SAT, **app)

    report = _run(world)

    assert _ids(report.mismatches) == [G1]
    assert report.restart == _utc("2027-01-17T03:30:00Z")


def test_teams_are_compared_by_abbreviation_not_by_id(world: ShadowWorld) -> None:
    """TeamRefOut carries the app's internal id, never nba.com's: the
    stored nba ids go through dataset.TEAMS to abbreviations."""
    _seen_then_written(world, G1, home="LAC", away="MIA", home_score=101, away_score=99)
    world.app_final(G1, SAT, home="LAC", away="MIA", home_score=101, away_score=99)

    report = _run(world)

    assert list(report.mismatches) == []
    assert report.games_compared == 1


def test_games_are_matched_by_nba_game_id(world: ShadowWorld) -> None:
    """The same teams and score under another nba id do not match: the
    stored game is awaiting Kaggle, the other one missing."""
    _seen_then_written(world, G1)
    world.app_final(G2, SAT)

    report = _run(world)

    assert report.games_compared == 0
    assert report.awaiting_kaggle == 1
    assert _ids(report.missing) == [G2]
    assert list(report.mismatches) == []


@pytest.mark.parametrize("listed", ["scheduled", "absent"])
def test_a_game_the_app_has_not_final_is_awaiting_kaggle_and_not_counted(
    world: ShadowWorld, listed: str
) -> None:
    _seen_then_written(world, G1)
    if listed == "scheduled":
        world.app_scheduled(G1, SAT)

    report = _run(world)

    assert report.awaiting_kaggle == 1
    assert report.games_compared == 0
    assert report.game_days == 0
    assert list(report.mismatches) == []
    assert list(report.missing) == []
    assert report.proven is False


# ------------------------------------------------------------------- missing


def test_an_app_final_game_on_a_swept_date_absent_from_the_store_is_missing(
    world: ShadowWorld,
) -> None:
    _seen_then_written(world, G1)
    world.app_final(G1, SAT)
    world.app_final(G2, SAT)

    report = _run(world)

    assert _ids(report.missing) == [G2]
    assert report.restart == _utc("2027-01-17T03:30:00Z"), "the end of the date's last sweep"


def test_a_late_tip_off_is_on_its_eastern_date(world: ShadowWorld) -> None:
    """`date` is naive US Eastern: a 22:30 tip-off on Saturday belongs to
    Saturday's sweeps (its UTC date is Sunday), never through UTC."""
    _seen_then_written(world, G1)
    world.app_final(G1, SAT)
    world.app_final(G2, SAT, tip_off=datetime(2027, 1, 16, 22, 30))
    world.app_final(G3, SUN, tip_off=datetime(2027, 1, 17, 0, 30))  # Sunday 00:30 ET

    report = _run(world)

    assert _ids(report.missing) == [G2]


def test_a_date_with_no_requested_sweep_has_nothing_missing(world: ShadowWorld) -> None:
    world.line("2027-01-17T03:00:00Z", SAT, requested=False)
    world.app_final(G1, SAT)
    world.app_final(G2, date(2027, 1, 10))
    world.app_scheduled(G3, SAT)

    report = _run(world)

    assert list(report.missing) == []
    assert report.restart is None


def test_a_scheduled_game_on_a_swept_date_is_not_missing(world: ShadowWorld) -> None:
    _seen_then_written(world, G1)
    world.app_final(G1, SAT)
    world.app_scheduled(G2, SAT)

    report = _run(world)

    assert list(report.missing) == []


# ------------------------------------------------------------------ lateness


def test_lateness_one_and_two_are_on_time_and_three_is_late(world: ShadowWorld) -> None:
    """All three are seen in progress at 03:00. G1 turns Final and is
    written by the next sweep (1); G2 two sweeps later (2, on time); G3
    three (3, a failure)."""
    for game in (G1, G2, G3):
        world.store_game(game, SAT)
        world.app_final(game, SAT)
    world.line("2027-01-17T03:00:00Z", SAT, seen=[G1, G2, G3])
    world.line("2027-01-17T03:30:00Z", SAT, written=[G1], waiting=[G2, G3])
    world.line("2027-01-17T04:00:00Z", SAT, written=[G2], waiting=[G3])
    world.line("2027-01-17T04:30:00Z", SAT, written=[G3])

    report = _run(world)

    assert {item.nba_game_id: item.sweeps for item in report.late} == {G3: 3}
    assert list(report.mismatches) == []
    assert report.restart == _utc("2027-01-17T04:30:00Z")


def test_lateness_counts_from_the_last_sweep_that_saw_it_not_final(world: ShadowWorld) -> None:
    world.store_game(G4, SAT)
    world.app_final(G4, SAT)
    world.line("2027-01-17T03:00:00Z", SAT, seen=[G4])
    world.line("2027-01-17T03:30:00Z", SAT, seen=[G4])
    world.line("2027-01-17T04:00:00Z", SAT, seen=[G4])
    world.line("2027-01-17T04:30:00Z", SAT, written=[G4])

    report = _run(world)

    assert list(report.late) == []
    assert report.games_compared == 1


def test_a_failed_source_call_line_still_counts_as_a_sweep(world: ShadowWorld) -> None:
    """A line whose source call failed (requested, no games) is a sweep the
    game waited through."""
    world.store_game(G1, SAT)
    world.app_final(G1, SAT)
    world.line("2027-01-17T03:00:00Z", SAT, seen=[G1])
    world.line("2027-01-17T03:30:00Z", SAT, waiting=[G1])
    world.line("2027-01-17T04:00:00Z", SAT, waiting=[G1])
    world.line("2027-01-17T04:30:00Z", SAT, written=[G1])

    report = _run(world)

    assert _ids(report.late) == [G1]


def test_a_game_never_seen_unfinished_counts_from_when_it_became_due(
    world: ShadowWorld,
) -> None:
    """G5 is due at 03:00, not returned, and written at 03:30: on time. G6
    is due from 03:00 and written only at 04:30: late."""
    for game in (G5, G6):
        world.store_game(game, SAT)
        world.app_final(game, SAT)
    world.line("2027-01-17T02:30:00Z", SAT)  # neither due yet
    world.line("2027-01-17T03:00:00Z", SAT, waiting=[G5, G6])
    world.line("2027-01-17T03:30:00Z", SAT, written=[G5], waiting=[G6])
    world.line("2027-01-17T04:00:00Z", SAT, waiting=[G6])
    world.line("2027-01-17T04:30:00Z", SAT, written=[G6])

    report = _run(world)

    assert _ids(report.late) == [G6]


# ------------------------------------------------------------------ restart


def test_the_count_restarts_after_the_latest_failure(world: ShadowWorld) -> None:
    """A mismatch on day one; fourteen clean days after it, 8 games each."""
    first = date(2027, 1, 4)
    world.store_game(G1, first, home_score=100)
    world.app_final(G1, first, home_score=101)
    world.line("2027-01-05T03:00:00Z", first, seen=[G1])
    world.line("2027-01-05T03:30:00Z", first, written=[G1])
    world.clean_days(date(2027, 1, 5), [8] * 14, 22601000)

    report = _run(world)

    assert _ids(report.mismatches) == [G1]
    assert report.restart == _utc("2027-01-05T03:30:00Z")
    assert report.games_compared == 112
    assert report.game_days == 14
    assert report.proven is True


def test_a_later_failure_restarts_the_count_again(world: ShadowWorld) -> None:
    """Seven clean days, a mismatch on the eighth, seven more clean days:
    only the last seven count."""
    next_id = world.clean_days(date(2027, 1, 4), [8] * 7, 22601000)
    eighth = date(2027, 1, 11)
    world.store_game(next_id, eighth, away_score=99)
    world.app_final(next_id, eighth, away_score=98)
    world.line("2027-01-12T03:00:00Z", eighth, seen=[next_id])
    world.line("2027-01-12T03:30:00Z", eighth, written=[next_id])
    world.clean_days(date(2027, 1, 12), [8] * 7, next_id + 1)

    report = _run(world)

    assert _ids(report.mismatches) == [next_id]
    assert report.restart == _utc("2027-01-12T03:30:00Z")
    assert report.games_compared == 56
    assert report.game_days == 7
    assert report.proven is False


def test_a_missing_game_restarts_at_the_end_of_its_dates_last_sweep(world: ShadowWorld) -> None:
    """G1 is written at 03:30, G2 missing from Saturday, whose last sweep is
    at 04:00: G1 is before the restart, Sunday's G3 after it."""
    world.store_game(G1, SAT)
    world.app_final(G1, SAT)
    world.app_final(G2, SAT)
    world.line("2027-01-17T03:00:00Z", SAT, seen=[G1])
    world.line("2027-01-17T03:30:00Z", SAT, written=[G1])
    world.line("2027-01-17T04:00:00Z", SAT)
    world.store_game(G3, SUN)
    world.app_final(G3, SUN)
    world.line("2027-01-18T03:00:00Z", SUN, seen=[G3])
    world.line("2027-01-18T03:30:00Z", SUN, written=[G3])

    report = _run(world)

    assert _ids(report.missing) == [G2]
    assert report.restart == _utc("2027-01-17T04:00:00Z")
    assert report.games_compared == 1
    assert report.game_days == 1


def test_a_late_game_restarts_at_its_write_time(world: ShadowWorld) -> None:
    world.store_game(G1, SAT)
    world.app_final(G1, SAT)
    world.line("2027-01-17T03:00:00Z", SAT, seen=[G1])
    world.line("2027-01-17T03:30:00Z", SAT, waiting=[G1])
    world.line("2027-01-17T04:00:00Z", SAT, waiting=[G1])
    world.line("2027-01-17T04:30:00Z", SAT, written=[G1])
    world.clean_days(SUN, [3], 22601000)

    report = _run(world)

    assert _ids(report.late) == [G1]
    assert report.restart == _utc("2027-01-17T04:30:00Z")
    assert report.games_compared == 3
    assert report.game_days == 1


# ------------------------------------------------------------------- proven


@pytest.mark.parametrize(
    ("per_day", "games", "days", "proven"),
    [
        ([7] * 12 + [8] * 2, 100, 14, True),
        ([8] * 14, 112, 14, True),
        ([8] * 13, 104, 13, False),
        ([7] * 13 + [8], 99, 14, False),
    ],
    ids=["14-days-100-games", "14-days-112-games", "13-days", "99-games"],
)
def test_proven_needs_14_game_days_and_100_games_without_a_failure(
    world: ShadowWorld, per_day: list[int], games: int, days: int, proven: bool
) -> None:
    world.clean_days(date(2027, 1, 4), per_day, 22601000)

    report = _run(world)

    assert report.games_compared == games
    assert report.game_days == days
    assert report.restart is None
    assert report.proven is proven


def test_game_days_are_distinct_eastern_dates_not_calendar_days(world: ShadowWorld) -> None:
    """A gap of calendar days (an All-Star break) counts nothing: fourteen
    game days spread over a month are fourteen."""
    next_id = 22601000
    for week in range(7):
        next_id = world.clean_days(date(2027, 1, 4 + 4 * week), [8, 8], next_id)

    report = _run(world)

    assert report.game_days == 14
    assert report.games_compared == 112
    assert report.proven is True


def test_a_failure_on_the_last_day_is_not_proven(world: ShadowWorld) -> None:
    next_id = world.clean_days(date(2027, 1, 4), [8] * 14, 22601000)
    last = date(2027, 1, 17)
    world.app_final(next_id, last)  # the app has it, the scraper never wrote it
    world.line("2027-01-18T04:00:00Z", last)

    report = _run(world)

    assert _ids(report.missing) == [next_id]
    assert report.games_compared == 0
    assert report.proven is False


def test_compare_reads_no_network(world: ShadowWorld) -> None:
    """Pure: the suite's conftest fails any socket or urlopen, and the
    report comes from the arguments alone."""
    _seen_then_written(world, G1)
    world.app_final(G1, SAT)

    assert _run(world).games_compared == 1

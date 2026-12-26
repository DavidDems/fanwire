"""Tests for events/' read interface for predictions/ (EVENTS-023):
game_outcomes, upcoming_games, final_games and eastern_instant.

Pinned: eastern_instant reads a naive datetime as US Eastern wall time and
returns an aware UTC instant (an aware argument is a ValueError), on both
2027 DST switch days; game_outcomes maps a completed stored game to a
FinalOutcome (played wins over a schedule row), else a schedule row to a
ScheduledOutcome (teams None while undecided), else leaves the id out;
upcoming_games is the unplayed, decided schedule rows whose starts_at is in
[start, end), by starts_at then nba_game_id; final_games is every completed
game from a season on, by date then nba_game_id; every result is a frozen
dataclass with exactly the spec's fields; and the query counts are fixed
(game_outcomes 0 / 2 / 2, upcoming_games 1, final_games 1).

Spec: .ai/tasks/EVENTS-023/task.json. Not-yet-existing names are imported
inside each test so one missing name fails its own tests, not the module.
"""

from __future__ import annotations

import dataclasses
import typing
from datetime import UTC, datetime, timedelta
from itertools import count
from zoneinfo import ZoneInfo

import pytest

from app.db import make_session_factory
from app.events.models import Game, ScheduledGame, Team
from app.events.service import TeamRef
from tests.clear_tables import clear_tables
from tests.events.eras_support import ERAS_READ
from tests.events.players_support import (
    add_team,
    make_players_engine,
    recorded_statements,
)

# Ids of their own, clear of players_support's counters.
_nba_game_ids = count(42_600_001)


@pytest.fixture()
def engine(postgres_url):
    engine = make_players_engine(postgres_url)
    yield engine
    clear_tables(engine)
    engine.dispose()


@pytest.fixture()
def session_factory(engine):
    return make_session_factory(engine)


@pytest.fixture()
def session(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def teams(session):
    return (
        add_team(session, "BOS", "Boston Celtics"),
        add_team(session, "LAL", "Los Angeles Lakers"),
        add_team(session, "NYK", "New York Knicks"),
    )


def _ref(team: Team) -> TeamRef:
    return TeamRef(id=team.id, name=team.name, abbreviation=team.abbreviation)


def _game(
    session,
    *,
    home: Team,
    away: Team,
    when: datetime,
    season: str,
    home_score: int = 110,
    away_score: int = 100,
    game_type: str = "regular",
    nba_game_id: int | None = None,
) -> Game:
    game = Game(
        nba_game_id=next(_nba_game_ids) if nba_game_id is None else nba_game_id,
        home_team_id=home.id,
        away_team_id=away.id,
        date=when,
        season=season,
        home_score=home_score,
        away_score=away_score,
        game_type=game_type,
    )
    session.add(game)
    session.flush()
    return game


def _scheduled(
    session,
    *,
    home: Team | None,
    away: Team | None,
    when: datetime,
    season: str,
    time_tbd: bool = False,
    game_type: str = "regular",
    nba_game_id: int | None = None,
) -> ScheduledGame:
    row = ScheduledGame(
        nba_game_id=next(_nba_game_ids) if nba_game_id is None else nba_game_id,
        season=season,
        date=when,
        time_tbd=time_tbd,
        game_type=game_type,
        home_team_id=None if home is None else home.id,
        away_team_id=None if away is None else away.id,
    )
    session.add(row)
    session.flush()
    return row


def _utc(*args: int) -> datetime:
    return datetime(*args, tzinfo=UTC)


def _assert_frozen(value, field: str) -> None:
    assert dataclasses.is_dataclass(value)
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(value, field, None)


def _field_names(cls) -> set[str]:
    return {field.name for field in dataclasses.fields(cls)}


# ------------------------------------------------------------ eastern_instant

PINNED_INSTANTS = [
    (datetime(2027, 3, 14, 19, 30), "2027-03-14T23:30:00+00:00"),
    (datetime(2027, 3, 14, 0, 0), "2027-03-14T05:00:00+00:00"),
    (datetime(2027, 11, 7, 19, 30), "2027-11-08T00:30:00+00:00"),
    (datetime(2027, 11, 7, 0, 0), "2027-11-07T04:00:00+00:00"),
    (datetime(2026, 12, 25, 12, 0), "2026-12-25T17:00:00+00:00"),
]


@pytest.mark.parametrize(("naive", "expected"), PINNED_INSTANTS)
def test_eastern_instant_pinned_conversions(naive, expected):
    from app.events.service import eastern_instant

    instant = eastern_instant(naive)

    assert instant.isoformat() == expected
    assert instant.utcoffset() == timedelta(0)


@pytest.mark.parametrize(
    "aware",
    [
        datetime(2027, 3, 14, 19, 30, tzinfo=UTC),
        datetime(2027, 3, 14, 19, 30, tzinfo=ZoneInfo("America/New_York")),
    ],
)
def test_eastern_instant_refuses_an_aware_datetime(aware):
    from app.events.service import eastern_instant

    with pytest.raises(ValueError):
        eastern_instant(aware)


def test_eastern_is_new_york_zone():
    from app.events.service import EASTERN

    assert EASTERN == ZoneInfo("America/New_York")


# ------------------------------------------------------------- the dataclasses

FINAL_OUTCOME_FIELDS = {
    "nba_game_id",
    "season",
    "game_type",
    "date",
    "starts_at",
    "home_team",
    "away_team",
    "home_score",
    "away_score",
}
SCHEDULED_OUTCOME_FIELDS = {
    "nba_game_id",
    "season",
    "game_type",
    "date",
    "starts_at",
    "time_tbd",
    "home_team",
    "away_team",
}
UPCOMING_GAME_FIELDS = {
    "nba_game_id",
    "season",
    "date",
    "time_tbd",
    "game_type",
    "starts_at",
    "home_team_id",
    "away_team_id",
}
FINAL_GAME_FIELDS = {
    "nba_game_id",
    "season",
    "date",
    "game_type",
    "starts_at",
    "home_team_id",
    "away_team_id",
    "home_score",
    "away_score",
}


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("FinalOutcome", FINAL_OUTCOME_FIELDS),
        ("ScheduledOutcome", SCHEDULED_OUTCOME_FIELDS),
        ("UpcomingGame", UPCOMING_GAME_FIELDS),
        ("FinalGame", FINAL_GAME_FIELDS),
    ],
)
def test_dataclass_has_exactly_the_spec_fields(name, expected):
    from app.events import service

    cls = getattr(service, name)
    assert dataclasses.is_dataclass(cls)
    assert _field_names(cls) == expected


def test_game_outcome_is_the_union_of_the_two_outcomes():
    from app.events.service import FinalOutcome, GameOutcome, ScheduledOutcome

    assert set(typing.get_args(GameOutcome)) == {FinalOutcome, ScheduledOutcome}


# --------------------------------------------------------------- game_outcomes


def test_game_outcomes_final_scheduled_and_absent_in_one_call(session, teams):
    from app.events.service import FinalOutcome, ScheduledOutcome, game_outcomes

    bos, lal, _ = teams
    played = _game(
        session,
        home=bos,
        away=lal,
        when=datetime(2026, 12, 25, 12, 0),
        season="2026-27",
        game_type="regular",
        home_score=118,
        away_score=112,
    )
    coming = _scheduled(
        session,
        home=lal,
        away=bos,
        when=datetime(2027, 1, 10, 19, 30),
        season="2026-27",
    )
    absent = next(_nba_game_ids)
    session.commit()

    outcomes = game_outcomes(session, [played.nba_game_id, coming.nba_game_id, absent])

    assert set(outcomes) == {played.nba_game_id, coming.nba_game_id}
    assert outcomes[played.nba_game_id] == FinalOutcome(
        nba_game_id=played.nba_game_id,
        season="2026-27",
        game_type="regular",
        date=datetime(2026, 12, 25, 12, 0),
        starts_at=_utc(2026, 12, 25, 17, 0),
        home_team=_ref(bos),
        away_team=_ref(lal),
        home_score=118,
        away_score=112,
    )
    assert outcomes[coming.nba_game_id] == ScheduledOutcome(
        nba_game_id=coming.nba_game_id,
        season="2026-27",
        game_type="regular",
        date=datetime(2027, 1, 10, 19, 30),
        starts_at=_utc(2027, 1, 11, 0, 30),
        time_tbd=False,
        home_team=_ref(lal),
        away_team=_ref(bos),
    )
    _assert_frozen(outcomes[played.nba_game_id], "home_score")
    _assert_frozen(outcomes[coming.nba_game_id], "starts_at")


def test_game_outcomes_of_nothing_is_empty(session, teams):
    from app.events.service import game_outcomes

    assert game_outcomes(session, []) == {}


def test_a_game_in_both_tables_is_final(session, teams):
    from app.events.service import FinalOutcome, game_outcomes

    bos, lal, _ = teams
    played = _game(
        session,
        home=bos,
        away=lal,
        when=datetime(2027, 2, 1, 19, 0),
        season="2026-27",
        home_score=99,
        away_score=101,
    )
    _scheduled(
        session,
        home=bos,
        away=lal,
        when=datetime(2027, 2, 1, 19, 0),
        season="2026-27",
        nba_game_id=played.nba_game_id,
    )
    session.commit()

    outcome = game_outcomes(session, [played.nba_game_id])[played.nba_game_id]

    assert isinstance(outcome, FinalOutcome)
    assert (outcome.home_score, outcome.away_score) == (99, 101)


def test_an_uncompleted_games_row_is_not_final(session, teams):
    from app.events.service import ScheduledOutcome, game_outcomes

    bos, lal, _ = teams
    unplayed = _game(
        session,
        home=bos,
        away=lal,
        when=datetime(2027, 2, 3, 19, 30),
        season="2026-27",
        home_score=0,
        away_score=0,
    )
    _scheduled(
        session,
        home=bos,
        away=lal,
        when=datetime(2027, 2, 3, 19, 30),
        season="2026-27",
        nba_game_id=unplayed.nba_game_id,
    )
    alone = _game(
        session,
        home=lal,
        away=bos,
        when=datetime(2027, 2, 4, 19, 30),
        season="2026-27",
        home_score=0,
        away_score=0,
    )
    session.commit()

    outcomes = game_outcomes(session, [unplayed.nba_game_id, alone.nba_game_id])

    assert isinstance(outcomes[unplayed.nba_game_id], ScheduledOutcome)
    assert alone.nba_game_id not in outcomes


def test_a_time_tbd_row_starts_at_midnight_eastern(session, teams):
    from app.events.service import ScheduledOutcome, game_outcomes

    bos, lal, _ = teams
    tbd = _scheduled(
        session,
        home=bos,
        away=lal,
        when=datetime(2027, 4, 20, 0, 0),
        season="2026-27",
        time_tbd=True,
        game_type="playoffs",
    )
    session.commit()

    outcome = game_outcomes(session, [tbd.nba_game_id])[tbd.nba_game_id]

    assert outcome == ScheduledOutcome(
        nba_game_id=tbd.nba_game_id,
        season="2026-27",
        game_type="playoffs",
        date=datetime(2027, 4, 20, 0, 0),
        starts_at=_utc(2027, 4, 20, 4, 0),
        time_tbd=True,
        home_team=_ref(bos),
        away_team=_ref(lal),
    )


def test_an_undecided_schedule_row_is_an_outcome_with_no_teams(session, teams):
    from app.events.service import ScheduledOutcome, game_outcomes

    bos, _, _ = teams
    neither = _scheduled(
        session,
        home=None,
        away=None,
        when=datetime(2026, 12, 16, 20, 30),
        season="2026-27",
        game_type="cup-final",
    )
    one_side = _scheduled(
        session,
        home=bos,
        away=None,
        when=datetime(2026, 12, 13, 19, 30),
        season="2026-27",
    )
    session.commit()

    outcomes = game_outcomes(session, [neither.nba_game_id, one_side.nba_game_id])

    assert outcomes[neither.nba_game_id] == ScheduledOutcome(
        nba_game_id=neither.nba_game_id,
        season="2026-27",
        game_type="cup-final",
        date=datetime(2026, 12, 16, 20, 30),
        starts_at=_utc(2026, 12, 17, 1, 30),
        time_tbd=False,
        home_team=None,
        away_team=None,
    )
    assert outcomes[one_side.nba_game_id].home_team == _ref(bos)
    assert outcomes[one_side.nba_game_id].away_team is None


DST_DAYS = [
    # (naive Eastern date, season, expected starts_at)
    (datetime(2027, 3, 14, 19, 30), "2026-27", _utc(2027, 3, 14, 23, 30)),
    (datetime(2027, 3, 14, 0, 0), "2026-27", _utc(2027, 3, 14, 5, 0)),
    (datetime(2027, 11, 7, 19, 30), "2027-28", _utc(2027, 11, 8, 0, 30)),
    (datetime(2027, 11, 7, 0, 0), "2027-28", _utc(2027, 11, 7, 4, 0)),
]


def test_game_outcomes_on_both_2027_dst_switches(session, teams):
    from app.events.service import game_outcomes

    bos, lal, _ = teams
    rows = [
        _scheduled(
            session,
            home=bos,
            away=lal,
            when=naive,
            season=season,
            time_tbd=naive.hour == 0,
        )
        for naive, season, _ in DST_DAYS
    ]
    played_march = _game(
        session, home=lal, away=bos, when=datetime(2027, 3, 14, 19, 30), season="2026-27"
    )
    played_november = _game(
        session, home=lal, away=bos, when=datetime(2027, 11, 7, 19, 30), season="2027-28"
    )
    session.commit()

    outcomes = game_outcomes(
        session,
        [row.nba_game_id for row in rows] + [played_march.nba_game_id, played_november.nba_game_id],
    )

    for row, (naive, _, expected) in zip(rows, DST_DAYS, strict=True):
        outcome = outcomes[row.nba_game_id]
        assert outcome.date == naive
        assert outcome.starts_at == expected
        assert outcome.starts_at.utcoffset() == timedelta(0)
    assert outcomes[played_march.nba_game_id].starts_at == _utc(2027, 3, 14, 23, 30)
    assert outcomes[played_november.nba_game_id].starts_at == _utc(2027, 11, 8, 0, 30)


# --------------------------------------------------------------- upcoming_games


def test_upcoming_games_half_open_and_ordered(session, teams):
    from app.events.service import UpcomingGame, upcoming_games

    bos, lal, nyk = teams
    at_start = _scheduled(
        session, home=bos, away=lal, when=datetime(2027, 1, 10, 19, 0), season="2026-27"
    )
    # Same tip-off, a lower nba_game_id: it sorts first.
    tie_low = _scheduled(
        session,
        home=nyk,
        away=bos,
        when=datetime(2027, 1, 11, 19, 30),
        season="2026-27",
        nba_game_id=42_500_001,
    )
    tie_high = _scheduled(
        session,
        home=lal,
        away=nyk,
        when=datetime(2027, 1, 11, 19, 30),
        season="2026-27",
        nba_game_id=42_500_002,
    )
    _scheduled(  # exactly at end: out
        session, home=lal, away=bos, when=datetime(2027, 1, 12, 19, 0), season="2026-27"
    )
    _scheduled(  # before start: out
        session, home=lal, away=bos, when=datetime(2027, 1, 10, 18, 59), season="2026-27"
    )
    session.commit()

    start = _utc(2027, 1, 11, 0, 0)  # 2027-01-10 19:00 Eastern
    end = _utc(2027, 1, 13, 0, 0)  # 2027-01-12 19:00 Eastern
    games = upcoming_games(session, start, end)

    assert [game.nba_game_id for game in games] == [
        at_start.nba_game_id,
        tie_low.nba_game_id,
        tie_high.nba_game_id,
    ]
    assert games[0] == UpcomingGame(
        nba_game_id=at_start.nba_game_id,
        season="2026-27",
        date=datetime(2027, 1, 10, 19, 0),
        time_tbd=False,
        game_type="regular",
        starts_at=_utc(2027, 1, 11, 0, 0),
        home_team_id=bos.id,
        away_team_id=lal.id,
    )
    _assert_frozen(games[0], "starts_at")


def test_upcoming_games_takes_bounds_in_any_zone(session, teams):
    from app.events.service import upcoming_games

    bos, lal, _ = teams
    row = _scheduled(
        session, home=bos, away=lal, when=datetime(2027, 1, 10, 19, 0), season="2026-27"
    )
    session.commit()
    pacific = ZoneInfo("America/Los_Angeles")

    inside = upcoming_games(
        session,
        datetime(2027, 1, 10, 16, 0, tzinfo=pacific),
        datetime(2027, 1, 10, 17, 0, tzinfo=pacific),
    )
    after = upcoming_games(
        session,
        datetime(2027, 1, 10, 16, 1, tzinfo=pacific),
        datetime(2027, 1, 10, 17, 0, tzinfo=pacific),
    )

    assert [game.nba_game_id for game in inside] == [row.nba_game_id]
    assert after == []


def test_upcoming_games_leaves_out_played_and_undecided_rows(session, teams):
    from app.events.service import upcoming_games

    bos, lal, _ = teams
    kept = _scheduled(
        session, home=bos, away=lal, when=datetime(2027, 2, 2, 19, 30), season="2026-27"
    )
    played = _game(session, home=lal, away=bos, when=datetime(2027, 2, 3, 19, 30), season="2026-27")
    _scheduled(
        session,
        home=lal,
        away=bos,
        when=datetime(2027, 2, 3, 19, 30),
        season="2026-27",
        nba_game_id=played.nba_game_id,
    )
    _scheduled(session, home=None, away=None, when=datetime(2027, 2, 4, 20, 0), season="2026-27")
    _scheduled(session, home=bos, away=None, when=datetime(2027, 2, 5, 20, 0), season="2026-27")
    _scheduled(session, home=None, away=lal, when=datetime(2027, 2, 6, 20, 0), season="2026-27")
    session.commit()

    games = upcoming_games(session, _utc(2027, 2, 1), _utc(2027, 2, 10))

    assert [game.nba_game_id for game in games] == [kept.nba_game_id]


def test_upcoming_games_on_both_2027_dst_switches(session, teams):
    from app.events.service import upcoming_games

    bos, lal, _ = teams
    rows = [
        _scheduled(
            session,
            home=bos,
            away=lal,
            when=naive,
            season=season,
            time_tbd=naive.hour == 0,
        )
        for naive, season, _ in DST_DAYS
    ]
    session.commit()

    march = upcoming_games(session, _utc(2027, 3, 14, 5, 0), _utc(2027, 3, 14, 23, 31))
    november = upcoming_games(session, _utc(2027, 11, 7, 4, 0), _utc(2027, 11, 8, 0, 31))

    assert [(g.nba_game_id, g.starts_at, g.time_tbd) for g in march] == [
        (rows[1].nba_game_id, _utc(2027, 3, 14, 5, 0), True),
        (rows[0].nba_game_id, _utc(2027, 3, 14, 23, 30), False),
    ]
    assert [(g.nba_game_id, g.starts_at, g.date) for g in november] == [
        (rows[3].nba_game_id, _utc(2027, 11, 7, 4, 0), datetime(2027, 11, 7, 0, 0)),
        (rows[2].nba_game_id, _utc(2027, 11, 8, 0, 30), datetime(2027, 11, 7, 19, 30)),
    ]
    # One minute short of each midnight game: it is out.
    assert rows[1].nba_game_id not in {
        g.nba_game_id for g in upcoming_games(session, _utc(2027, 3, 14, 5, 1), _utc(2027, 3, 15))
    }
    assert rows[3].nba_game_id not in {
        g.nba_game_id for g in upcoming_games(session, _utc(2027, 11, 7, 4, 1), _utc(2027, 11, 8))
    }


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (datetime(2027, 1, 1), _utc(2027, 1, 2)),
        (_utc(2027, 1, 1), datetime(2027, 1, 2)),
        (datetime(2027, 1, 1), datetime(2027, 1, 2)),
    ],
)
def test_upcoming_games_refuses_a_naive_bound(session, start, end):
    from app.events.service import upcoming_games

    with pytest.raises(ValueError):
        upcoming_games(session, start, end)


# ------------------------------------------------------------------ final_games


def test_final_games_season_bound_and_order(session, teams):
    from app.events.service import FinalGame, final_games

    bos, lal, nyk = teams
    _game(session, home=bos, away=lal, when=datetime(2025, 4, 1, 19, 30), season="2024-25")
    late = _game(
        session,
        home=bos,
        away=lal,
        when=datetime(2026, 3, 1, 19, 30),
        season="2025-26",
        game_type="regular",
        home_score=120,
        away_score=115,
        nba_game_id=42_400_009,
    )
    # Same date, ids out of insertion order: nba_game_id breaks the tie.
    tie_high = _game(
        session,
        home=nyk,
        away=bos,
        when=datetime(2025, 11, 1, 19, 30),
        season="2025-26",
        nba_game_id=42_400_005,
    )
    tie_low = _game(
        session,
        home=lal,
        away=nyk,
        when=datetime(2025, 11, 1, 19, 30),
        season="2025-26",
        nba_game_id=42_400_004,
    )
    next_season = _game(
        session,
        home=lal,
        away=bos,
        when=datetime(2027, 11, 7, 19, 30),
        season="2027-28",
        game_type="playoffs",
        home_score=101,
        away_score=99,
    )
    # A 0-0 row and an unplayed schedule row: neither is a final game.
    _game(
        session,
        home=bos,
        away=nyk,
        when=datetime(2026, 1, 5, 19, 30),
        season="2025-26",
        home_score=0,
        away_score=0,
    )
    _scheduled(session, home=bos, away=nyk, when=datetime(2026, 1, 6, 19, 30), season="2025-26")
    session.commit()

    games = final_games(session, "2025-26")

    assert [game.nba_game_id for game in games] == [
        tie_low.nba_game_id,
        tie_high.nba_game_id,
        late.nba_game_id,
        next_season.nba_game_id,
    ]
    assert games[2] == FinalGame(
        nba_game_id=late.nba_game_id,
        season="2025-26",
        date=datetime(2026, 3, 1, 19, 30),
        game_type="regular",
        starts_at=_utc(2026, 3, 2, 0, 30),
        home_team_id=bos.id,
        away_team_id=lal.id,
        home_score=120,
        away_score=115,
    )
    assert games[3].starts_at == _utc(2027, 11, 8, 0, 30)
    assert games[3].game_type == "playoffs"
    _assert_frozen(games[0], "home_score")

    assert [game.nba_game_id for game in final_games(session, "2027-28")] == [
        next_season.nba_game_id
    ]
    assert final_games(session, "2028-29") == []


@pytest.mark.parametrize(
    "season", ["2025", "2025-27", "2025-25", "25-26", "2025-2026", "2025/26", "abcd-ef", ""]
)
def test_final_games_refuses_a_malformed_season(session, season):
    from app.events.service import final_games

    with pytest.raises(ValueError):
        final_games(session, season)


# ---------------------------------------------------------------- query counts


def test_game_outcomes_query_counts(engine, session_factory, teams, session):
    from app.events.service import game_outcomes

    bos, lal, nyk = teams
    ids: list[int] = []
    for n in range(10):
        ids.append(
            _game(
                session,
                home=(bos, lal, nyk)[n % 3],
                away=(lal, nyk, bos)[n % 3],
                when=datetime(2026, 11, 1 + n, 19, 30),
                season="2026-27",
            ).nba_game_id
        )
    for n in range(10):
        ids.append(
            _scheduled(
                session,
                home=None if n == 0 else (bos, lal, nyk)[n % 3],
                away=None if n == 0 else (lal, nyk, bos)[n % 3],
                when=datetime(2027, 1, 1 + n, 19, 30),
                season="2026-27",
            ).nba_game_id
        )
    ids.extend(next(_nba_game_ids) for _ in range(5))
    session.commit()
    assert len(ids) == 25

    def count_for(batch: list[int]) -> int:
        with session_factory() as fresh, recorded_statements(engine) as statements:
            game_outcomes(fresh, batch)
        return len(statements)

    assert count_for([]) == 0
    # EVENTS-026: + the eras read, once the batch names a team.
    assert 2 <= count_for([ids[0]]) <= 2 + ERAS_READ  # a final id: the schedule query still runs
    assert 2 <= count_for([ids[10]]) <= 2 + ERAS_READ
    assert 2 <= count_for(ids) <= 2 + ERAS_READ


def test_upcoming_games_query_count(engine, session_factory, teams, session):
    from app.events.service import upcoming_games

    bos, lal, nyk = teams
    for n in range(30):
        _scheduled(
            session,
            home=(bos, lal, nyk)[n % 3],
            away=(lal, nyk, bos)[n % 3],
            when=datetime(2027, 1, 1 + n, 19, 30),
            season="2026-27",
        )
    session.commit()

    def count_for(days: int) -> tuple[int, int]:
        start = _utc(2027, 1, 1, 5, 0)  # midnight Eastern
        with session_factory() as fresh, recorded_statements(engine) as statements:
            games = upcoming_games(fresh, start, start + timedelta(days=days))
        return len(games), len(statements)

    assert count_for(1) == (1, 1)
    assert count_for(30) == (30, 1)


def test_final_games_query_count(engine, session_factory, teams, session):
    from app.events.service import final_games

    bos, lal, nyk = teams
    for start in (2024, 2025, 2026):
        season = f"{start}-{str(start + 1)[-2:]}"
        for n in range(5):
            _game(
                session,
                home=(bos, lal, nyk)[n % 3],
                away=(lal, nyk, bos)[n % 3],
                when=datetime(start, 11, 1 + n, 19, 30),
                season=season,
            )
    session.commit()

    def count_for(season: str) -> tuple[int, int]:
        with session_factory() as fresh, recorded_statements(engine) as statements:
            games = final_games(fresh, season)
        return len(games), len(statements)

    assert count_for("2026-27") == (5, 1)
    assert count_for("2024-25") == (15, 1)

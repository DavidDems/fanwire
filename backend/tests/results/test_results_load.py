"""The files write_season writes load through load_nba_history unchanged, and
a later Kaggle-shaped load of the same game adds its box score
(EVENTS-019, .ai/tasks/EVENTS-019/task.json, "Loads").

Against the suite's `postgres_url` Postgres, so this module is exempt from
the no-network fixture (conftest.py). The game is 22500001, TOR 124 - LAL
123 in three overtimes, as the shared fixture (tests/fixtures/nba_data/)
holds it with its box score and quarter scores; the scraper's record of it
has no quarter fields, so its line score is blank until Kaggle's load.
"""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

import pytest

from app.db import Base, make_engine, make_session_factory
from app.events import nba_history
from app.results.csv_writer import write_season
from app.results.ids import read_schedule
from app.results.store import RawStore
from tests.clear_tables import clear_tables
from tests.events.test_nba_history import (
    FIXTURE_DIR,
    LAL,
    TOR,
    _box_count,
    _copy_fixture,
    _game,
    _snapshot,
    _team,
)
from tests.results.support import raw_game

SEASON = "2025-26"
GAME = 22500001
SCHEDULE = FIXTURE_DIR / "LeagueSchedule25_26.csv"


@pytest.fixture()
def session_factory(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield make_session_factory(engine)
    clear_tables(engine)
    engine.dispose()


def _load(session_factory, data_dir: Path) -> nba_history.SeasonReport:
    with session_factory() as session:
        report = nba_history.load_nba_history(session, data_dir, [SEASON])
    return report.seasons[SEASON]


def _scraper_files(tmp_path: Path) -> Path:
    """The scraper's files for one game, built the way the sweep will: the
    API game matched to its schedule row, stored, then written."""
    row = read_schedule(SCHEDULE, SEASON).match(datetime(2025, 11, 1).date(), TOR, LAL)
    assert row.nba_game_id == GAME
    game = raw_game(
        game_id=15000001,
        when="2025-11-01T23:30:00.000Z",
        home="TOR",
        visitor="LAL",
        home_score=124,
        visitor_score=123,
        season=2025,
    )
    store = RawStore(tmp_path / "results")
    assert store.put(SEASON, row, game) is True
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    write_season(store, SEASON, SCHEDULE, out_dir)
    return out_dir


def _fixture_box_rows(nba_game_id: int) -> int:
    with (FIXTURE_DIR / "PlayerStatistics.csv").open(newline="", encoding="utf-8") as f:
        return len({r["personId"] for r in csv.DictReader(f) if int(r["gameId"]) == nba_game_id})


def test_scraper_files_load_then_kaggle_adds_the_box_score(session_factory, tmp_path: Path) -> None:
    out_dir = _scraper_files(tmp_path)

    first = _load(session_factory, out_dir)
    assert first.games_loaded == 1
    assert first.missing_box_scores == (GAME,)
    assert first.games_conflicting == ()
    with session_factory() as session:
        game = _game(session, GAME)
        assert game is not None
        assert game.home_team_id == _team(session, TOR).id
        assert game.away_team_id == _team(session, LAL).id
        assert (game.home_score, game.away_score) == (124, 123)
        assert game.date.replace(tzinfo=None) == datetime(2025, 11, 1, 19, 30)
        assert game.home_line_score is None
        assert game.away_line_score is None
        assert _box_count(session, GAME) == 0
        before = _snapshot(session)

    second = _load(session_factory, out_dir)
    assert second.games_already_present == 1
    assert second.games_loaded == 0
    assert second.games_updated == 0
    assert second.box_score_rows_loaded == 0
    with session_factory() as session:
        assert _snapshot(session) == before

    kaggle = _load(session_factory, _copy_fixture(tmp_path))
    assert kaggle.games_updated == 1
    assert kaggle.games_conflicting == ()
    with session_factory() as session:
        game = _game(session, GAME)
        assert game is not None
        assert (game.home_score, game.away_score) == (124, 123)
        assert game.home_line_score == [25, 25, 25, 25, 10, 8, 6]
        assert game.away_line_score == [26, 24, 25, 25, 10, 8, 5]
        assert _box_count(session, GAME) == _fixture_box_rows(GAME)
        assert _box_count(session, GAME) > 0

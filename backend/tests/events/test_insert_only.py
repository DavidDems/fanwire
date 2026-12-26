"""Tests for load_nba_history's insert-only mode (EVENTS-021,
.ai/tasks/EVENTS-021/task.json).

`load_nba_history(session, data_dir, seasons=None, *, insert_only=False)`.
With insert_only, a new game is inserted as today; a stored game whose teams
or score disagree is still reported in `games_conflicting` and left as
stored; every other stored game is counted `games_already_present` and none
of its columns or box-score rows change. The scraper's load runs this way:
its files carry blank line scores and its tip-off and arena may differ from
Kaggle's, which owns everything but the final score (ADR 0047).

The game is 22500001, TOR 124 - LAL 123 in three overtimes: the shared
fixture (tests/fixtures/nba_data/) holds it with its line scores and box
score and no arena; the scraper-shaped files are built the way the sweep
builds them (raw store, then write_season), with a 19:00 tip-off instead of
19:30 and the schedule row's arena. Against the suite's Postgres.
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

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
)
from tests.results.support import raw_game

SEASON = "2025-26"
GAME = 22500001
SCHEDULE = FIXTURE_DIR / "LeagueSchedule25_26.csv"


@pytest.fixture()
def session_factory(postgres_url: str) -> Any:
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield make_session_factory(engine)
    clear_tables(engine)
    engine.dispose()


def _scraper_files(
    tmp_path: Path, home_score: int = 124, visitor_score: int = 123, name: str = "scraper"
) -> Path:
    """The scraper's five files for game 22500001: blank line scores, no box
    score, tip-off 19:00 EDT (Kaggle's is 19:30), the schedule row's arena."""
    row = read_schedule(SCHEDULE, SEASON).match(date(2025, 11, 1), TOR, LAL)
    assert row.nba_game_id == GAME
    game = raw_game(
        game_id=15000001,
        when="2025-11-01T23:00:00.000Z",
        home="TOR",
        visitor="LAL",
        home_score=home_score,
        visitor_score=visitor_score,
        season=2025,
    )
    store = RawStore(tmp_path / name / "raw")
    assert store.put(SEASON, row, game) is True
    out_dir = tmp_path / name / "out"
    out_dir.mkdir(parents=True)
    write_season(store, SEASON, SCHEDULE, out_dir)
    return out_dir


def _load(session_factory: Any, data_dir: Path, seasons: list[str], **kwargs: Any) -> Any:
    with session_factory() as session:
        return nba_history.load_nba_history(session, data_dir, seasons, **kwargs)


def _kaggle_game(session_factory: Any, tmp_path: Path) -> tuple[Any, ...]:
    """Load the Kaggle fixture's 2025-26 and return 22500001's stored fields."""
    _load(session_factory, _copy_fixture(tmp_path), [SEASON])
    return _fields(session_factory)


def _fields(session_factory: Any) -> tuple[Any, ...]:
    with session_factory() as session:
        game = _game(session, GAME)
        assert game is not None
        return (
            game.home_line_score,
            game.away_line_score,
            game.venue,
            game.date,
            game.home_score,
            game.away_score,
            _box_count(session, GAME),
        )


def test_insert_only_is_keyword_only_and_off_by_default() -> None:
    import inspect

    parameter = inspect.signature(nba_history.load_nba_history).parameters["insert_only"]
    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
    assert parameter.default is False


def test_the_kaggle_load_stores_line_scores_and_a_box_score(session_factory, tmp_path) -> None:
    home_line, away_line, venue, when, home, away, box = _kaggle_game(session_factory, tmp_path)

    assert home_line == [25, 25, 25, 25, 10, 8, 6]
    assert away_line == [26, 24, 25, 25, 10, 8, 5]
    assert when.replace(tzinfo=None) == datetime(2025, 11, 1, 19, 30)
    assert (home, away) == (124, 123)
    assert box > 0
    assert venue is None


def test_a_scraper_load_of_a_stored_game_changes_nothing_and_reports_it_present(
    session_factory, tmp_path
) -> None:
    before = _kaggle_game(session_factory, tmp_path)
    with session_factory() as session:
        snapshot = _snapshot(session)

    report = _load(session_factory, _scraper_files(tmp_path), [SEASON], insert_only=True)

    season = report.seasons[SEASON]
    assert season.games_already_present == 1
    assert season.games_loaded == 0
    assert season.games_updated == 0
    assert season.box_score_rows_loaded == 0
    assert season.games_conflicting == ()
    assert _fields(session_factory) == before
    with session_factory() as session:
        assert _snapshot(session) == snapshot


def test_without_insert_only_the_same_scraper_load_would_update_the_game(
    session_factory, tmp_path
) -> None:
    """The control: the default mode is today's, which overwrites what the
    insert-only mode keeps."""
    before = _kaggle_game(session_factory, tmp_path)

    report = _load(session_factory, _scraper_files(tmp_path), [SEASON])

    assert report.seasons[SEASON].games_updated == 1
    after = _fields(session_factory)
    assert after != before
    assert after[0] is None  # the line score blanked: what insert-only prevents


def test_a_scraper_load_with_a_different_score_is_one_conflict_and_changes_nothing(
    session_factory, tmp_path
) -> None:
    before = _kaggle_game(session_factory, tmp_path)
    with session_factory() as session:
        snapshot = _snapshot(session)

    report = _load(
        session_factory,
        _scraper_files(tmp_path, home_score=125, visitor_score=123),
        [SEASON],
        insert_only=True,
    )

    season = report.seasons[SEASON]
    assert season.games_conflicting == (
        nba_history.GameConflict(
            nba_game_id=GAME,
            stored_home_nba_team_id=TOR,
            stored_away_nba_team_id=LAL,
            stored_home_score=124,
            stored_away_score=123,
            dataset_home_nba_team_id=TOR,
            dataset_away_nba_team_id=LAL,
            dataset_home_score=125,
            dataset_away_score=123,
        ),
    )
    assert season.games_updated == 0
    assert season.games_loaded == 0
    assert _fields(session_factory) == before
    with session_factory() as session:
        assert _snapshot(session) == snapshot


def test_a_scraper_load_of_a_new_game_inserts_it(session_factory, tmp_path) -> None:
    _load(session_factory, _copy_fixture(tmp_path), ["2024-25"])
    with session_factory() as session:
        assert _game(session, GAME) is None

    report = _load(session_factory, _scraper_files(tmp_path), [SEASON], insert_only=True)

    season = report.seasons[SEASON]
    assert season.games_loaded == 1
    assert season.games_already_present == 0
    assert season.missing_box_scores == (GAME,)
    home_line, away_line, venue, when, home, away, box = _fields(session_factory)
    assert (home, away) == (124, 123)
    assert when.replace(tzinfo=None) == datetime(2025, 11, 1, 19, 0)
    assert venue == "Scotiabank Arena"
    assert home_line is None
    assert away_line is None
    assert box == 0


def test_a_kaggle_load_after_an_insert_only_one_still_completes_the_game(
    session_factory, tmp_path
) -> None:
    """Insert-only is the scraper's mode only: the default load after it
    fills the line score and box score as today."""
    _load(session_factory, _scraper_files(tmp_path), [SEASON], insert_only=True)

    report = _load(session_factory, _copy_fixture(tmp_path), [SEASON])

    assert report.seasons[SEASON].games_updated == 1
    home_line, _, _, _, _, _, box = _fields(session_factory)
    assert home_line == [25, 25, 25, 25, 10, 8, 6]
    assert box > 0

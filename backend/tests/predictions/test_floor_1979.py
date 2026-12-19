"""EVENTS-027: elo-mov-1 is unaffected by games before 2003-04 (ADR 0058).

The events floor moved to 1979-80, so the fixture's 1985-86 game (Seattle
SuperSonics at the Lakers, game 28500123) is stored beside the 2024-25 and
2025-26 games. Against the real database:

- `final_games(session, "2003-04")` leaves it out;
- `refresh_forecasts` replays the same games and writes the same team_ratings
  rows as with a fixture that does not have it;
- loading it after a refresh makes the next refresh write and rewrite no
  team_ratings row (the rows keep their row versions);
- GET /predictions/seasons/1985-86/ratings names the featured model and an
  empty team list.

The 1985-86 game is loaded by the real loader from tests/fixtures/nba_data;
"without" is a tmp_path copy with that game's rows taken out.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text

from app.db import make_session_factory
from app.dependencies import get_session, get_settings
from app.events import nba_history
from app.events.models import Game
from app.events.service import final_games
from app.main import app
from app.predictions import live
from app.settings import Settings
from tests.events.floor_support import (
    FIXTURE_DIR,
    GAME_1985,
    LAKERS_PLAYERS,
    SEATTLE_PLAYERS,
    copy_fixture,
    read_csv,
    write_csv,
)
from tests.predictions import db_clock, support
from tests.predictions.live_support import ELO_KEY, add_elo, report_fields

NOW = datetime(2026, 12, 20, 17, 0, tzinfo=UTC)


@pytest.fixture(scope="module")
def db(postgres_url):
    database = support.create_timed_schema(postgres_url)
    yield database
    support.drop_schema(database)


@pytest.fixture()
def world(db):
    support.reset(db.engine)
    with db.engine.begin() as conn:
        conn.execute(text("TRUNCATE players, player_game_stats RESTART IDENTITY CASCADE"))
    db_clock.set_clock(db.engine, NOW)
    return SimpleNamespace(
        engine=db.engine, clock=db.clock, factory=make_session_factory(db.clock), db=db
    )


def _without_the_1985_game(tmp_path: Path) -> Path:
    data_dir = copy_fixture(tmp_path)
    people = {str(person) for person in SEATTLE_PLAYERS + LAKERS_PLAYERS}
    for name, column, values in (
        ("Games.csv", "gameId", {str(GAME_1985)}),
        ("TeamStatistics.csv", "gameId", {str(GAME_1985)}),
        ("PlayerStatistics.csv", "gameId", {str(GAME_1985)}),
        ("Players.csv", "personId", people),
    ):
        header, rows = read_csv(data_dir / name)
        kept = [row for row in rows if row[column] not in values]
        assert len(kept) < len(rows), name
        write_csv(data_dir / name, header, kept)
    return data_dir


def _load(world, data_dir: Path) -> None:
    with make_session_factory(world.engine)() as session:
        nba_history.load_nba_history(session, data_dir)


def _stored_1985_game(world) -> int:
    with make_session_factory(world.engine)() as session:
        return session.scalar(
            select(func.count()).select_from(Game).where(Game.nba_game_id == GAME_1985)
        )


def _refresh(world):
    db_clock.set_clock(world.engine, NOW)
    with world.factory() as session:
        reports = live.refresh_forecasts(session, now=NOW)
        session.commit()
    assert [report.model_key for report in reports] == [ELO_KEY]
    return reports[0]


def _ratings(world) -> dict[tuple[int, int], tuple]:
    """The team_ratings rows by (nba game id, nba team id): the values and
    the row version (xmin), so a rewrite of an equal value still shows."""
    with world.engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT tr.nba_game_id, t.nba_team_id, tr.season, tr.game_date, "
                "tr.rating_before, tr.rating_after, tr.xmin::text AS version "
                "FROM team_ratings tr JOIN teams t ON t.id = tr.team_id"
            )
        ).all()
    return {(row.nba_game_id, row.nba_team_id): tuple(row)[2:] for row in rows}


def _values(ratings: dict[tuple[int, int], tuple]) -> dict[tuple[int, int], tuple]:
    return {key: row[:-1] for key, row in ratings.items()}


def test_final_games_from_2003_04_leaves_the_1985_86_game_out(world, tmp_path):
    _load(world, FIXTURE_DIR)

    assert _stored_1985_game(world) == 1
    with make_session_factory(world.engine)() as session:
        replayed = {game.nba_game_id for game in final_games(session, "2003-04")}
        everything = {game.nba_game_id for game in final_games(session, "1979-80")}
    assert GAME_1985 not in replayed
    assert replayed < everything
    assert everything - replayed == {GAME_1985}


def test_a_refresh_writes_the_same_ratings_with_the_game_stored_as_without_it(world, tmp_path):
    _load(world, _without_the_1985_game(tmp_path))
    add_elo(world.engine)
    without_report = report_fields(_refresh(world))
    without = _values(_ratings(world))
    assert without

    support.reset(world.engine)
    with world.engine.begin() as conn:
        conn.execute(text("TRUNCATE players, player_game_stats RESTART IDENTITY CASCADE"))
    _load(world, FIXTURE_DIR)
    add_elo(world.engine)
    assert _stored_1985_game(world) == 1
    with_report = report_fields(_refresh(world))
    with_game = _values(_ratings(world))

    assert with_report == without_report
    assert with_game == without
    assert all(Decimal(row[3]) > 0 for row in with_game.values())


def test_loading_the_game_after_a_refresh_leaves_the_next_refresh_nothing_to_write(world, tmp_path):
    _load(world, _without_the_1985_game(tmp_path))
    add_elo(world.engine)
    _refresh(world)
    before = _ratings(world)
    assert before

    _load(world, FIXTURE_DIR)
    assert _stored_1985_game(world) == 1
    report = _refresh(world)

    assert report.ratings_written == 0
    assert report.ratings_rewritten is False
    assert report.games_replayed == len({game for game, _ in before})
    assert _ratings(world) == before


@pytest.fixture()
def api(world):
    saved = dict(app.dependency_overrides)
    factory = make_session_factory(world.clock)
    settings = Settings(
        database_url="postgresql+psycopg://unused", _env_file=None, predictions_enabled=True
    )

    def _session():
        with factory() as session:
            yield session

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_session] = _session
    yield TestClient(app)
    app.dependency_overrides.clear()
    app.dependency_overrides.update(saved)


def test_the_1985_86_ratings_name_the_featured_model_and_no_teams(world, api):
    _load(world, FIXTURE_DIR)
    add_elo(world.engine)
    assert _stored_1985_game(world) == 1
    _refresh(world)

    response = api.get("/predictions/seasons/1985-86/ratings")

    assert response.status_code == 200, response.text
    assert response.json() == {"model_key": ELO_KEY, "season": "1985-86", "teams": []}

"""EVENTS-027: the data floor moves to 1979-80 (ADR 0058 item 5).

`app.events.dataset.FIRST_SEASON_START` is 1979. `validate_seasons`, the
loader's default season list, `schedule.py`'s file-season check and the
SportsDataLoad event check all follow it: "1979-80" is accepted and "1978-79"
is rejected with the existing wording ("is before 1979-80"). An older game
loads with its era names and a null plus-minus; from 1996-97 the dataset's
own plus-minus loads as the whole number it is.

Built from tests/fixtures/nba_data, whose one 1985-86 game is Seattle at the
Lakers; shape cases re-number it into another season in a tmp_path copy.
"""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.db import Base, make_engine, make_session_factory
from app.events import dataset, load_handler, nba_history, schedule
from app.events.dataset import DatasetError
from app.events.models import Game, Player, PlayerGameStats
from tests.clear_tables import clear_tables
from tests.events.floor_support import (
    FIXTURE_DIR,
    GAME_1985,
    LAKERS_PLAYERS,
    SEATTLE_PLAYERS,
    copy_fixture,
    edit_box_rows,
    renumber_game,
)


@pytest.fixture()
def session_factory(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield make_session_factory(engine)
    clear_tables(engine)
    engine.dispose()


# ------------------------------------------------------------------- the floor


def test_the_first_season_start_is_1979():
    assert dataset.FIRST_SEASON_START == 1979


@pytest.mark.parametrize("season", ["1979-80", "1985-86", "2003-04"])
def test_validate_seasons_accepts_every_season_from_1979_80(season):
    assert nba_history.validate_seasons([season]) == {season}


def test_validate_seasons_rejects_1978_79_with_the_existing_wording():
    with pytest.raises(DatasetError, match="before 1979-80"):
        nba_history.validate_seasons(["1978-79"])


def test_the_loader_default_loads_every_season_from_1979_80(session_factory):
    with session_factory() as session:
        report = nba_history.load_nba_history(session, FIXTURE_DIR)

    assert sorted(report.seasons) == ["1985-86", "2024-25", "2025-26"]
    assert report.seasons["1985-86"].games_loaded == 1


def test_the_loader_accepts_1979_80_and_rejects_1978_79(session_factory):
    with session_factory() as session:
        report = nba_history.load_nba_history(session, FIXTURE_DIR, seasons=["1985-86"])
    assert sorted(report.seasons) == ["1985-86"]

    with session_factory() as session, pytest.raises(DatasetError, match="before 1979-80"):
        nba_history.load_nba_history(session, FIXTURE_DIR, seasons=["1978-79"])


def test_a_schedule_file_is_read_from_1979_80_and_not_before(tmp_path):
    for name in ("LeagueSchedule78_79.csv", "LeagueSchedule79_80.csv", "LeagueSchedule85_86.csv"):
        (tmp_path / name).write_text("", encoding="utf-8")

    assert schedule.schedule_seasons(tmp_path, None, []) == ["1979-80", "1985-86"]


def test_the_sports_data_load_event_accepts_1979_80_and_rejects_1978_79():
    assert load_handler._seasons({"seasons": ["1985-86", "1979-80"]}) == ["1979-80", "1985-86"]

    with pytest.raises(load_handler.InvalidLoadEvent, match="before 1979-80"):
        load_handler._seasons({"seasons": ["1978-79"]})


# ------------------------------------------------------------ the shapes below


def _plus_minus_by_person(session, game_id: int) -> dict[int, int | None]:
    return dict(
        session.execute(
            select(Player.nba_person_id, PlayerGameStats.plus_minus)
            .join(PlayerGameStats, PlayerGameStats.player_id == Player.id)
            .join(Game, Game.id == PlayerGameStats.game_id)
            .where(Game.nba_game_id == game_id)
        ).all()
    )


def test_the_1985_86_game_loads_with_every_plus_minus_null(session_factory):
    with session_factory() as session:
        nba_history.load_nba_history(session, FIXTURE_DIR)

    with session_factory() as session:
        stored = _plus_minus_by_person(session, GAME_1985)
    assert stored == dict.fromkeys(SEATTLE_PLAYERS + LAKERS_PLAYERS)


def test_a_1979_game_with_a_zero_plus_minus_loads_it_as_null(session_factory, tmp_path):
    # Before 1996-97 the dataset's plus-minus is not a record: 0.0 is not a 0.
    data_dir = copy_fixture(tmp_path)
    renumber_game(data_dir, 27900123, "1979-11-10 20:00:00")
    edit_box_rows(data_dir, 27900123, SEATTLE_PLAYERS[0], plusMinusPoints="0.0")
    edit_box_rows(data_dir, 27900123, SEATTLE_PLAYERS[1], plusMinusPoints="7.0")

    with session_factory() as session:
        nba_history.load_nba_history(session, data_dir)

    with session_factory() as session:
        stored = _plus_minus_by_person(session, 27900123)
    assert stored[SEATTLE_PLAYERS[0]] is None
    assert stored[SEATTLE_PLAYERS[1]] is None


def test_a_1996_97_game_loads_its_plus_minus_as_integers(session_factory, tmp_path):
    data_dir = copy_fixture(tmp_path)
    renumber_game(data_dir, 29600123, "1996-11-10 20:00:00")
    edit_box_rows(data_dir, 29600123, SEATTLE_PLAYERS[0], plusMinusPoints="0.0")
    edit_box_rows(data_dir, 29600123, SEATTLE_PLAYERS[1], plusMinusPoints="7.0")
    edit_box_rows(data_dir, 29600123, LAKERS_PLAYERS[0], plusMinusPoints="-7.0")
    edit_box_rows(data_dir, 29600123, LAKERS_PLAYERS[1], plusMinusPoints="")

    with session_factory() as session:
        nba_history.load_nba_history(session, data_dir)

    with session_factory() as session:
        stored = _plus_minus_by_person(session, 29600123)
    assert stored == {
        SEATTLE_PLAYERS[0]: 0,
        SEATTLE_PLAYERS[1]: 7,
        LAKERS_PLAYERS[0]: -7,
        LAKERS_PLAYERS[1]: None,
    }

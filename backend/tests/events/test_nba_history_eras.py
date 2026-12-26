"""EVENTS-026: the loader and the franchise eras (ADR 0058 item 6).

`nba_history.load_nba_history` does two new things:

- every run makes `team_eras` equal FRANCHISE_ERAS for the teams stored,
  in its own transaction (insert missing, update changed, delete absent);
- it checks each game it stores or updates: the home and away nickname
  Games.csv carries (`hometeamName`, `awayteamName`) must equal the
  nickname of that team's era for the game's season. A mismatch, or a game
  in a season for which the team has no era, raises DatasetError naming the
  game id, the nba team id, the season, and both names (the dataset's and
  the era's); nothing is written.

The shared fixture (tests/fixtures/nba_data) loads unchanged; failure cases
edit a copy in tmp_path.
"""

from __future__ import annotations

import csv
import shutil
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.db import Base, make_engine, make_session_factory
from app.events import nba_history
from app.events.dataset import DatasetError
from app.events.models import Game, Player, PlayerGameStats, Team
from tests.clear_tables import clear_tables

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "nba_data"

TOR = 1610612761
BOS = 1610612738
GSW = 1610612744
LAL = 1610612747
CHARLOTTE = 1610612766


@pytest.fixture()
def session_factory(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield make_session_factory(engine)
    clear_tables(engine)
    engine.dispose()


def _copy_fixture(tmp_path: Path) -> Path:
    data_dir = tmp_path / "nba"
    shutil.copytree(FIXTURE_DIR, data_dir)
    return data_dir


def _read(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames or []), list(reader)


def _write(path: Path, header: list[str], rows: list[dict[str, str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=header, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _edit_games(data_dir: Path, game_id: str, **changes: str) -> None:
    path = data_dir / "Games.csv"
    header, rows = _read(path)
    hits = [row for row in rows if row["gameId"] == game_id]
    assert hits, game_id
    for row in hits:
        row.update(changes)
    _write(path, header, rows)


def _append_game(data_dir: Path, copy_of: str, **changes: str) -> None:
    path = data_dir / "Games.csv"
    header, rows = _read(path)
    source = next(row for row in rows if row["gameId"] == copy_of)
    rows.append({**source, **changes})
    _write(path, header, rows)


def _eras_stored(session) -> set[tuple]:
    from app.events.models import TeamEra

    return {
        tuple(row)
        for row in session.execute(
            select(
                Team.nba_team_id,
                TeamEra.first_season,
                TeamEra.last_season,
                TeamEra.name,
                TeamEra.nickname,
                TeamEra.abbreviation,
                TeamEra.conference,
                TeamEra.division,
            ).join(Team, Team.id == TeamEra.team_id)
        )
    }


def _eras_in_code() -> set[tuple]:
    from app.events.franchises import FRANCHISE_ERAS

    return {
        (
            e.nba_team_id,
            e.first_season,
            e.last_season,
            e.name,
            e.nickname,
            e.abbreviation,
            e.conference,
            e.division,
        )
        for e in FRANCHISE_ERAS
    }


def _assert_nothing_written(session_factory) -> None:
    from app.events.models import TeamEra

    with session_factory() as session:
        for model in (Team, Game, Player, PlayerGameStats, TeamEra):
            assert session.scalar(select(func.count()).select_from(model)) == 0, model.__name__


# ---------------------------------------------------------------- the sync


def test_a_clean_load_makes_team_eras_equal_the_franchise_eras_of_the_30_teams(session_factory):
    with session_factory() as session:
        nba_history.load_nba_history(session, FIXTURE_DIR)

    with session_factory() as session:
        stored = _eras_stored(session)
        assert session.scalar(select(func.count()).select_from(Team)) == 30
    assert stored == _eras_in_code()
    assert len(stored) > 30


def test_a_second_load_leaves_team_eras_as_they_are(session_factory):
    with session_factory() as session:
        nba_history.load_nba_history(session, FIXTURE_DIR)
    with session_factory() as session:
        nba_history.load_nba_history(session, FIXTURE_DIR)

    with session_factory() as session:
        assert _eras_stored(session) == _eras_in_code()


def test_a_load_repairs_a_stale_era_row_and_removes_a_stray_one(session_factory):
    from app.events.models import TeamEra

    with session_factory() as session:
        nba_history.load_nba_history(session, FIXTURE_DIR)
    with session_factory() as session:
        row = session.scalars(select(TeamEra).order_by(TeamEra.id)).first()
        row.name = "Wrong Name"
        session.add(
            TeamEra(
                team_id=row.team_id,
                first_season="1901-02",
                last_season=None,
                name="Ghosts",
                nickname="Ghosts",
                abbreviation="GHO",
                conference="Eastern",
                division="Central",
            )
        )
        session.commit()

    with session_factory() as session:
        nba_history.load_nba_history(session, FIXTURE_DIR)

    with session_factory() as session:
        assert _eras_stored(session) == _eras_in_code()


# ---------------------------------------------------------- the name check


def test_the_shared_fixture_passes_the_name_check(session_factory):
    with session_factory() as session:
        report = nba_history.load_nba_history(session, FIXTURE_DIR)

    assert report.teams_created == 30
    assert sum(s.games_loaded for s in report.seasons.values()) > 0


@pytest.mark.parametrize(
    ("column", "bad", "team_id", "dataset_name", "era_name"),
    [
        ("hometeamName", "Warriorz", GSW, "Warriorz", "Warriors"),
        ("awayteamName", "Lakerz", LAL, "Lakerz", "Lakers"),
    ],
)
def test_a_nickname_that_is_not_the_era_s_is_a_dataset_error_naming_everything(
    session_factory, tmp_path, column, bad, team_id, dataset_name, era_name
):
    data_dir = _copy_fixture(tmp_path)
    _edit_games(data_dir, "22400003", **{column: bad})

    with session_factory() as session, pytest.raises(DatasetError) as raised:
        nba_history.load_nba_history(session, data_dir)

    message = str(raised.value)
    for fact in ("22400003", str(team_id), "2024-25", dataset_name, era_name):
        assert fact in message, (fact, message)
    _assert_nothing_written(session_factory)


def test_the_check_applies_to_a_game_that_is_already_stored(session_factory, tmp_path):
    with session_factory() as session:
        nba_history.load_nba_history(session, FIXTURE_DIR)
    with session_factory() as session:
        games = session.scalar(select(func.count()).select_from(Game))
    data_dir = _copy_fixture(tmp_path)
    _edit_games(data_dir, "22400001", hometeamName="Raptorz")

    with session_factory() as session, pytest.raises(DatasetError) as raised:
        nba_history.load_nba_history(session, data_dir)

    message = str(raised.value)
    for fact in ("22400001", str(TOR), "2024-25", "Raptorz", "Raptors"):
        assert fact in message, (fact, message)
    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(Game)) == games


def test_a_game_in_a_season_the_team_has_no_era_for_is_a_dataset_error(session_factory, tmp_path):
    """Charlotte had no team in 2003-04 (game ids 203xxxxx)."""
    data_dir = _copy_fixture(tmp_path)
    _append_game(
        data_dir,
        "22400001",
        gameId="20300001",
        gameDateTimeEst="2003-11-05 19:30:00",
        gameDate="2003-11-05 19:30:00",
        hometeamCity="Charlotte",
        hometeamName="Bobcats",
        hometeamId=str(CHARLOTTE),
        awayteamName="Celtics",
        awayteamId=str(BOS),
    )

    with session_factory() as session, pytest.raises(DatasetError) as raised:
        nba_history.load_nba_history(session, data_dir)

    message = str(raised.value)
    for fact in ("20300001", str(CHARLOTTE), "2003-04", "Bobcats"):
        assert fact in message, (fact, message)
    _assert_nothing_written(session_factory)


def test_a_game_with_a_correct_era_nickname_in_an_old_season_loads(session_factory, tmp_path):
    """Seattle's 2003-04 nickname is the era's, not today's."""
    data_dir = _copy_fixture(tmp_path)
    _append_game(
        data_dir,
        "22400001",
        gameId="20300002",
        gameDateTimeEst="2003-11-06 19:30:00",
        gameDate="2003-11-06 19:30:00",
        hometeamCity="Seattle",
        hometeamName="SuperSonics",
        hometeamId="1610612760",
        awayteamName="Celtics",
        awayteamId=str(BOS),
    )

    with session_factory() as session:
        nba_history.load_nba_history(session, data_dir)

    with session_factory() as session:
        assert session.scalar(select(Game).where(Game.nba_game_id == 20300002)) is not None
        assert _eras_stored(session) == _eras_in_code()


def test_today_s_nickname_for_an_old_season_is_a_dataset_error(session_factory, tmp_path):
    data_dir = _copy_fixture(tmp_path)
    _append_game(
        data_dir,
        "22400001",
        gameId="20300002",
        gameDateTimeEst="2003-11-06 19:30:00",
        gameDate="2003-11-06 19:30:00",
        hometeamCity="Oklahoma City",
        hometeamName="Thunder",
        hometeamId="1610612760",
        awayteamName="Celtics",
        awayteamId=str(BOS),
    )

    with session_factory() as session, pytest.raises(DatasetError) as raised:
        nba_history.load_nba_history(session, data_dir)

    message = str(raised.value)
    for fact in ("20300002", "1610612760", "2003-04", "Thunder", "SuperSonics"):
        assert fact in message, (fact, message)
    _assert_nothing_written(session_factory)

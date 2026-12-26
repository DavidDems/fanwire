"""EVENTS-027: two known bad box-score lines (brief 56's survey).

In game 28200175 (1982-83) player 77623, and in game 27900365 (1979-80)
player 77182, `playerteamId` names the home team while the line's home flag,
team city and nickname name the visitors. `app.events.dataset` lists exactly
those two (game id, person id) pairs as DISPUTED_BOX_SCORE_TEAMS. For a
listed line the loader takes the team from the home flag and names the pair
in its season's report (`SeasonReport.disputed_box_score_teams`, and the
season's report line); any other line whose `playerteamId` contradicts its
home flag is still a DatasetError and nothing is written.

Each case edits a tmp_path copy of the shared fixture: its 1985-86 game is
re-numbered to the real game id, and one of the visiting Lakers' lines gets
the real person id and the home team's `playerteamId`.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.db import Base, make_engine, make_session_factory
from app.events import dataset, nba_history
from app.events.dataset import DatasetError
from app.events.models import Game, Player, PlayerGameStats, Team
from tests.clear_tables import clear_tables
from tests.events.floor_support import (
    FIXTURE_DIR,
    LAKERS,
    LAKERS_PLAYERS,
    SEATTLE,
    copy_fixture,
    edit_box_rows,
    rename_person,
    renumber_game,
)

# (game id, person id, the game's date, its season)
DISPUTED_1982 = (28200175, 77623, "1982-11-05 20:00:00", "1982-83")
DISPUTED_1979 = (27900365, 77182, "1979-11-10 20:00:00", "1979-80")
VISITOR = LAKERS_PLAYERS[1]


@pytest.fixture()
def session_factory(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield make_session_factory(engine)
    clear_tables(engine)
    engine.dispose()


def _contradicting_line(tmp_path: Path, game_id: int, person_id: int, when: str) -> Path:
    """The fixture with its 1985-86 game as `game_id`, whose visiting player
    VISITOR is `person_id` and carries the home team's id as `playerteamId`,
    as the two real lines do."""
    data_dir = copy_fixture(tmp_path)
    renumber_game(data_dir, game_id, when)
    rename_person(data_dir, VISITOR, person_id)
    edit_box_rows(data_dir, game_id, person_id, playerteamId=str(SEATTLE))
    return data_dir


def test_the_constant_is_exactly_the_two_surveyed_lines():
    assert dataset.DISPUTED_BOX_SCORE_TEAMS == frozenset({(28200175, 77623), (27900365, 77182)})


@pytest.mark.parametrize("disputed", [DISPUTED_1982, DISPUTED_1979], ids=["1982-83", "1979-80"])
def test_a_listed_line_takes_its_team_from_the_home_flag_and_is_named_in_the_report(
    session_factory, tmp_path, disputed
):
    game_id, person_id, when, season = disputed
    data_dir = _contradicting_line(tmp_path, game_id, person_id, when)

    with session_factory() as session:
        report = nba_history.load_nba_history(session, data_dir)

    assert report.seasons[season].disputed_box_score_teams == ((game_id, person_id),)
    line = report.seasons[season].line()
    assert str(game_id) in line
    assert str(person_id) in line
    with session_factory() as session:
        stored = session.execute(
            select(Team.nba_team_id)
            .select_from(PlayerGameStats)
            .join(Game, Game.id == PlayerGameStats.game_id)
            .join(Player, Player.id == PlayerGameStats.player_id)
            .join(Team, Team.id == PlayerGameStats.team_id)
            .where(Game.nba_game_id == game_id, Player.nba_person_id == person_id)
        ).scalar_one()
    assert stored == LAKERS  # the visitors, not the playerteamId's SuperSonics


def test_a_load_with_no_disputed_line_reports_none(session_factory):
    with session_factory() as session:
        report = nba_history.load_nba_history(session, FIXTURE_DIR)

    assert report.seasons["1985-86"].games_loaded == 1
    assert {s.disputed_box_score_teams for s in report.seasons.values()} == {()}


@pytest.mark.parametrize(
    ("game_id", "person_id", "when"),
    [
        (28200175, 77624, "1982-11-05 20:00:00"),  # a line not in the set
        (28200176, 77623, "1982-11-05 20:00:00"),  # a listed person, another game
        (27900365, 77623, "1979-11-10 20:00:00"),  # a listed person, the other listed game
    ],
    ids=["unlisted-person", "listed-person-other-game", "listed-person-wrong-game"],
)
def test_any_other_contradicting_line_is_still_a_dataset_error(
    session_factory, tmp_path, game_id, person_id, when
):
    data_dir = _contradicting_line(tmp_path, game_id, person_id, when)

    with session_factory() as session, pytest.raises(DatasetError) as excinfo:
        nba_history.load_nba_history(session, data_dir)

    assert "contradicts its home flag" in str(excinfo.value)
    assert str(person_id) in str(excinfo.value)
    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(Game)) == 0


def test_a_listed_pair_is_read_by_its_game_not_only_its_person(session_factory, tmp_path):
    # Game 28200175 with the listed person is fine, but the same game carrying
    # a second contradicting line (an unlisted person) is still an error.
    game_id, person_id, when, _ = DISPUTED_1982
    data_dir = _contradicting_line(tmp_path, game_id, person_id, when)
    edit_box_rows(data_dir, game_id, LAKERS_PLAYERS[0], playerteamId=str(SEATTLE))

    with session_factory() as session, pytest.raises(DatasetError) as excinfo:
        nba_history.load_nba_history(session, data_dir)

    assert str(LAKERS_PLAYERS[0]) in str(excinfo.value)

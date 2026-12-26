"""EVENTS-025: the loader stores a blank plusMinusPoints as NULL (ADR 0058).

Built from tmp_path copies of tests/fixtures/nba_data (the shared fixture is
count-checked by test_nba_history.py, so it is not edited). The floor is still
2003-04, so only the "from 1996-97" half of the rule can run through the
loader; the before-1996 half is tests/events/test_dataset_plus_minus.py's.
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
GAME = "22400001"
TOR_FIRST = "9000001"  # plus-minus 5 in the shared fixture
TOR_SECOND = "9000002"


@pytest.fixture()
def session_factory(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield make_session_factory(engine)
    clear_tables(engine)
    engine.dispose()


def _data_dir(tmp_path: Path, **plus_minus_by_person: str) -> Path:
    """A copy of the fixture whose PlayerStatistics rows for GAME carry the
    given plusMinusPoints, by personId."""
    data_dir = tmp_path / "nba"
    shutil.copytree(FIXTURE_DIR, data_dir)
    path = data_dir / "PlayerStatistics.csv"
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        header = list(reader.fieldnames or [])
        rows = list(reader)
    hits = 0
    for row in rows:
        if row["gameId"] == GAME and row["personId"] in plus_minus_by_person:
            row["plusMinusPoints"] = plus_minus_by_person[row["personId"]]
            hits += 1
    assert hits == len(plus_minus_by_person)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=header, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return data_dir


def _plus_minus(session, person: str) -> int | None:
    return session.scalar(
        select(PlayerGameStats.plus_minus)
        .join(Game, Game.id == PlayerGameStats.game_id)
        .join(Player, Player.id == PlayerGameStats.player_id)
        .where(Game.nba_game_id == int(GAME))
        .where(Player.nba_person_id == int(person))
    )


def test_a_blank_plus_minus_loads_as_null_and_a_numbered_one_as_is(session_factory, tmp_path):
    data_dir = _data_dir(tmp_path, **{TOR_FIRST: "", TOR_SECOND: "-4.0"})

    with session_factory() as session:
        nba_history.load_nba_history(session, data_dir)

    with session_factory() as session:
        assert _plus_minus(session, TOR_FIRST) is None
        assert _plus_minus(session, TOR_SECOND) == -4


def test_an_untouched_fixture_line_keeps_its_number(session_factory, tmp_path):
    data_dir = _data_dir(tmp_path, **{TOR_SECOND: ""})

    with session_factory() as session:
        nba_history.load_nba_history(session, data_dir)

    with session_factory() as session:
        assert _plus_minus(session, TOR_FIRST) == 5


@pytest.mark.parametrize("bad", ["abc", "1.5"])
def test_a_malformed_plus_minus_is_a_dataset_error_and_nothing_is_written(
    session_factory, tmp_path, bad
):
    data_dir = _data_dir(tmp_path, **{TOR_FIRST: bad})

    with session_factory() as session, pytest.raises(DatasetError):
        nba_history.load_nba_history(session, data_dir)

    with session_factory() as session:
        for model in (Game, PlayerGameStats, Team):
            assert session.scalar(select(func.count()).select_from(model)) == 0, model

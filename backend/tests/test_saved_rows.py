"""tests/saved_rows.py: a later test gets the rows that were built, and its own copy of them."""

import pytest
from sqlalchemy import select, text

from app.db import Base, make_engine, make_session_factory
from app.events.models import Team
from tests.clear_tables import clear_tables
from tests.events.records_support import build_fixture
from tests.saved_rows import SavedRows


@pytest.fixture()
def engine(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield engine
    clear_tables(engine)
    engine.dispose()


@pytest.fixture(scope="module")
def saved():
    return SavedRows()


def _rows(engine):
    with engine.connect() as connection:
        return {
            table.name: sorted(map(repr, connection.execute(select(table))))
            for table in Base.metadata.sorted_tables
        }


def test_the_copy_is_every_row_as_built_after_a_test_changed_them(engine, saved):
    built = saved.load(engine, build_fixture)
    rows = _rows(engine)
    assert rows["games"] and rows["player_game_stats"]
    with engine.begin() as connection:
        connection.execute(text("UPDATE games SET home_score = 0"))
    built.games.clear()
    clear_tables(engine)

    copy = saved.load(engine, build_fixture)

    assert _rows(engine) == rows
    assert len(copy.games) == len(rows["games"])


def test_a_row_added_to_the_copy_gets_the_next_id(engine, saved):
    saved.load(engine, build_fixture)
    clear_tables(engine)
    saved.load(engine, build_fixture)

    with make_session_factory(engine)() as session:
        last = max(session.scalars(select(Team.id)))
        team = Team(
            nba_team_id=1, name="New", abbreviation="NEW", conference="East", division="Central"
        )
        session.add(team)
        session.commit()
        assert team.id == last + 1

"""`app.events.service.player_names`: display names for many players in one read (RATINGS-002)."""

from __future__ import annotations

import pytest
from sqlalchemy import event

from app.db import Base, make_engine, make_session_factory
from app.events.models import Player
from app.events.service import player_names
from tests.clear_tables import clear_tables


@pytest.fixture()
def session(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    with make_session_factory(engine)() as session:
        yield session
    clear_tables(engine)
    engine.dispose()


def _add(session, person_id, first, last) -> int:
    player = Player(nba_person_id=person_id, first_name=first, last_name=last)
    session.add(player)
    session.flush()
    return player.id


def test_names_are_first_then_last_and_unknown_ids_are_absent(session):
    larry = _add(session, 1, "Larry", "Bird")
    nameless = _add(session, 2, None, None)
    only_last = _add(session, 3, None, "Nene")
    session.commit()

    names = player_names(session, [larry, nameless, only_last, 999_999])

    assert names == {larry: "Larry Bird", only_last: "Nene"}


def test_it_reads_in_one_statement_and_none_for_no_ids(session):
    ids = [_add(session, n, "A", str(n)) for n in range(1, 6)]
    session.commit()
    statements: list[str] = []

    def record(conn, cursor, statement, *args):
        statements.append(statement)

    engine = session.get_bind()
    event.listen(engine, "before_cursor_execute", record)
    try:
        player_names(session, ids)
        assert len(statements) == 1
        player_names(session, [])
        assert len(statements) == 1
    finally:
        event.remove(engine, "before_cursor_execute", record)

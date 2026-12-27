"""EVENTS-026: reading the eras costs each changed endpoint at most one more
SQL statement than before (the one eras read; ADR 0058 item 6).

Each surface of test_eras_api is requested once, after a warm-up call, and
the statements it sends are searched for `team_eras`: exactly one may
mention it (a read of every team's eras, or a join in the statement that
already existed), and none may be sent per game, team or player. The
existing statement-count tests carry the +1 allowance (`ERAS_READ`) in their
own caps; this file pins that the allowance is spent once.
"""

from __future__ import annotations

import pytest

from app.db import Base, make_session_factory
from tests.clear_tables import clear_tables
from tests.events.eras_support import ERAS_READ, NEW, OLD, build_world
from tests.events.players_support import make_client, make_players_engine
from tests.events.seasons_support import statements_for
from tests.events.test_eras_api import SURFACES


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
def client(session_factory):
    return make_client(session_factory)


def test_the_allowance_is_one_statement():
    assert ERAS_READ == 1


@pytest.mark.parametrize("surface", list(SURFACES))
def test_a_surface_reads_the_eras_in_exactly_one_statement(
    engine, client, session_factory, surface
):
    spec = SURFACES[surface]
    world = build_world(session_factory, (OLD,), finals=spec.finals)

    statements = statements_for(engine, client, spec.url(world, OLD), **spec.params(world, OLD))

    reading = [s for s in statements if "team_eras" in s]
    assert len(reading) == ERAS_READ, statements


@pytest.mark.parametrize("surface", ["standings", "game detail and box score"])
def test_a_bigger_history_adds_no_statements(engine, client, session_factory, surface):
    spec = SURFACES[surface]
    world = build_world(session_factory, (OLD,))
    small = statements_for(engine, client, spec.url(world, OLD), **spec.params(world, OLD))
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    world = build_world(session_factory, (OLD, NEW), finals=True)

    large = statements_for(engine, client, spec.url(world, OLD), **spec.params(world, OLD))

    assert len(large) == len(small), (small, large)

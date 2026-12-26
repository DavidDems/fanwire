"""EVENTS-025: `player-plus-minus-game` never lists a line whose plus_minus
is NULL ("not recorded"), and such a line never holds the record. Postgres
sorts NULLs first in a descending order, so without the filter a null line
would head the list, most plainly when every numbered value is negative.
"""

from __future__ import annotations

from datetime import date

import pytest

from app.db import make_session_factory
from tests.clear_tables import clear_tables
from tests.events.players_support import (
    add_game,
    add_line,
    add_player,
    add_team,
    make_client,
    make_players_engine,
)

RECORD = "player-plus-minus-game"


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


def _build(session_factory, numbered: list[int]) -> tuple[list[int], int]:
    """One played line per number, plus one played line with a NULL
    plus_minus. Returns (the numbered players' ids, the null player's id)."""
    with session_factory() as session:
        bos, lal = add_team(session, "BOS"), add_team(session, "LAL")
        game = add_game(session, home=bos, away=lal, when=date(2003, 11, 1), season="2003-04")
        numbered_ids = []
        for n, value in enumerate(numbered):
            player = add_player(session, "Numbered", f"P{n}")
            add_line(session, game=game, team=bos, player=player, plus_minus=value)
            numbered_ids.append(player.id)
        null_player = add_player(session, "Not", "Recorded")
        add_line(session, game=game, team=lal, player=null_player, plus_minus=None)
        session.commit()
        return numbered_ids, null_player.id


def _entries(client) -> list[dict]:
    response = client.get(f"/events/records/{RECORD}")
    assert response.status_code == 200, response.text
    return response.json()["entries"]


def _holder(client) -> dict:
    response = client.get("/events/records/holders", params={"ids": RECORD})
    assert response.status_code == 200, response.text
    holder = response.json()["holders"][RECORD]
    assert holder is not None
    return holder


def test_a_null_line_is_never_listed_beside_numbered_ones(client, session_factory):
    numbered, null_player = _build(session_factory, [12, 0, -3])

    entries = _entries(client)

    assert [e["player"]["id"] for e in entries] == numbered
    assert [e["value"] for e in entries] == [12, 0, -3]
    assert null_player not in {e["player"]["id"] for e in entries}


def test_a_null_line_does_not_hold_the_record_when_every_number_is_negative(
    client, session_factory
):
    numbered, null_player = _build(session_factory, [-9, -2, -5])

    entries = _entries(client)

    assert [e["player"]["id"] for e in entries] == [numbered[1], numbered[2], numbered[0]]
    assert [e["value"] for e in entries] == [-2, -5, -9]
    assert null_player not in {e["player"]["id"] for e in entries}
    holder = _holder(client)
    assert holder["player"]["id"] == numbered[1]
    assert holder["value"] == -2

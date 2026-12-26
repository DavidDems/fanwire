"""EVENTS-027: a loaded 1985-86 game, read through the API.

The shared fixture's one 1985-86 game (Seattle SuperSonics 131 at home to the
Los Angeles Lakers 127, game 28500123) is loaded with the rest. It is stored
with a null plus-minus on every box-score line and names its teams as they
were (GET /events/games/{id}); GET /events/seasons lists 1985-86; and
GET /events/records, whose data window now starts there, names 1985-86 as
`since_season`, with the game the holder of the records its numbers top
(131 team points; 69 player points, Dale Ellis).
"""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.db import make_session_factory
from app.events import nba_history
from app.events.models import Game
from tests.clear_tables import clear_tables
from tests.events.floor_support import FIXTURE_DIR, GAME_1985
from tests.events.players_support import make_client, make_players_engine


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
    with session_factory() as session:
        nba_history.load_nba_history(session, FIXTURE_DIR)
    return make_client(session_factory)


def _game_id(session_factory) -> int:
    with session_factory() as session:
        return session.scalar(select(Game.id).where(Game.nba_game_id == GAME_1985))


def test_the_game_is_stored_with_era_names_and_null_plus_minus(client, session_factory):
    response = client.get(f"/events/games/{_game_id(session_factory)}")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["season"] == "1985-86"
    assert body["game_type"] == "regular"
    assert (body["home_score"], body["away_score"]) == (131, 127)
    assert body["home_team"]["name"] == "Seattle SuperSonics"
    assert body["home_team"]["abbreviation"] == "SEA"
    assert body["away_team"]["name"] == "Los Angeles Lakers"
    assert body["home_line_score"] == [30, 33, 34, 34]
    assert body["away_line_score"] == [31, 32, 32, 32]
    lines = body["home_box_score"]["players"] + body["away_box_score"]["players"]
    assert len(lines) == 4
    assert {line["plus_minus"] for line in lines} == {None}


def test_the_seasons_list_includes_1985_86(client):
    response = client.get("/events/seasons")

    assert response.status_code == 200, response.text
    assert response.json() == ["2025-26", "2024-25", "1985-86"]


def test_the_records_window_starts_at_1985_86(client):
    body = client.get("/events/records").json()

    assert body["since_season"] == "1985-86"
    assert body["through_season"] == "2025-26"


@pytest.mark.parametrize(
    ("record_id", "value", "who"),
    [
        ("team-most-points-game", 131, "Seattle SuperSonics"),
        ("player-points-game", 69, None),
    ],
)
def test_a_record_the_game_tops_names_it_and_since_1985_86(client, record_id, value, who):
    body = client.get(f"/events/records/{record_id}").json()

    assert body["since_season"] == "1985-86"
    first = body["entries"][0]
    assert first["value"] == value
    assert first["season"] == "1985-86"
    assert first["game"]["opponent_abbreviation"] in {"LAL", "SEA"}
    if who is not None:
        assert first["team"]["name"] == who
    else:
        assert (first["player"]["first_name"], first["player"]["last_name"]) == ("Dale", "Ellis")

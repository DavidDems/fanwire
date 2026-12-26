"""EVENTS-025: every surface that carries a line's plus_minus returns null,
not 0, for a line whose plus-minus was not recorded (ADR 0058): the game
detail's box score (GET /events/games/{id}), a player's game log
(GET /events/players/{id}/games), and the player_game attachment preview
(app.events.service.player_game_previews, then app.feed.views'
PlayerGamePreviewView, which the feed serves). A numbered line is unchanged.
"""

from __future__ import annotations

import dataclasses
from datetime import date

import pytest

from app.db import make_session_factory
from app.events.service import player_game_previews
from app.feed.views import PlayerGamePreviewView
from tests.clear_tables import clear_tables
from tests.events.players_support import (
    add_game,
    add_line,
    add_player,
    add_team,
    make_client,
    make_players_engine,
)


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


@pytest.fixture()
def world(session_factory):
    """One game; a numbered player (+9) and a not-recorded player (null)."""
    with session_factory() as session:
        bos, lal = add_team(session, "BOS"), add_team(session, "LAL")
        game = add_game(session, home=bos, away=lal, when=date(2003, 11, 1), season="2003-04")
        numbered = add_player(session, "Num", "Bered")
        unrecorded = add_player(session, "Not", "Recorded")
        numbered_line = add_line(
            session, game=game, team=bos, player=numbered, starter=True, plus_minus=9
        )
        null_line = add_line(
            session, game=game, team=bos, player=unrecorded, starter=False, plus_minus=None
        )
        session.commit()
        return {
            "game": game.id,
            "numbered": numbered.id,
            "unrecorded": unrecorded.id,
            "numbered_line": numbered_line.id,
            "null_line": null_line.id,
        }


def test_game_detail_returns_null_for_a_null_line_and_the_number_otherwise(client, world):
    response = client.get(f"/events/games/{world['game']}")

    assert response.status_code == 200, response.text
    rows = response.json()["home_box_score"]["players"]
    by_player = {row["player_id"]: row["plus_minus"] for row in rows}
    assert by_player == {world["numbered"]: 9, world["unrecorded"]: None}


def test_the_player_game_log_returns_null_for_a_null_line(client, world):
    (null_row,) = client.get(f"/events/players/{world['unrecorded']}/games").json()
    (numbered_row,) = client.get(f"/events/players/{world['numbered']}/games").json()

    assert null_row["plus_minus"] is None
    assert numbered_row["plus_minus"] == 9


def test_the_player_game_preview_and_its_feed_view_carry_null(session_factory, world):
    with session_factory() as session:
        previews = player_game_previews(session, [world["null_line"], world["numbered_line"]])

    assert previews[world["null_line"]].plus_minus is None
    assert previews[world["numbered_line"]].plus_minus == 9
    view = PlayerGamePreviewView(
        type="player_game", **dataclasses.asdict(previews[world["null_line"]])
    )
    assert view.plus_minus is None
    assert view.model_dump(mode="json")["plus_minus"] is None

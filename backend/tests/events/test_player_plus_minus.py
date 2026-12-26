"""Plus-minus on a player's profile, as a fact (EVENTS-028, ADR 0058 item 3).

Each career and season line of GET /events/players/{id} carries `plus_minus`,
the sum over the played lines whose plus-minus was recorded, and
`plus_minus_games`, how many such lines. A line whose games recorded none has
null and 0 (box scores before 1996-97 have no plus-minus). Nothing here ranks.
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
def player(session_factory):
    """Games: 1985-86 regular x2 (no plus-minus), 1996-97 regular x3 (+7, -2, +4;
    the fourth line is a did-not-play row), 1996-97 playoffs x1 (+5), and a
    1996-97 play-in game (+99) that no line counts."""
    with session_factory() as session:
        home, away = add_team(session, "AAA"), add_team(session, "BBB")
        who = add_player(session, "Test", "Player")
        old = date(1985, 11, 1)
        for day, season, kind, pm in (
            (old, "1985-86", "regular", None),
            (date(1985, 11, 3), "1985-86", "regular", None),
            (date(1996, 11, 2), "1996-97", "regular", 7),
            (date(1996, 11, 4), "1996-97", "regular", -2),
            (date(1996, 11, 6), "1996-97", "regular", 4),
            (date(1997, 4, 25), "1996-97", "playoffs", 5),
            (date(1997, 3, 1), "1996-97", "play-in", 99),
        ):
            game = add_game(session, home=home, away=away, when=day, season=season, game_type=kind)
            add_line(session, game=game, team=home, player=who, plus_minus=pm)
        dnp = add_game(session, home=home, away=away, when=date(1996, 11, 8), season="1996-97")
        add_line(session, game=dnp, team=home, player=who, seconds_played=None, plus_minus=50)
        session.commit()
        return who.id


def _detail(client, player_id: int) -> dict:
    response = client.get(f"/events/players/{player_id}")
    assert response.status_code == 200, response.text
    return response.json()


def _season(detail: dict, season: str, game_type: str) -> dict:
    (row,) = [r for r in detail["seasons"] if r["season"] == season and r["game_type"] == game_type]
    return row


def test_a_season_with_no_recorded_plus_minus_is_null_and_zero_games(client, player):
    row = _season(_detail(client, player), "1985-86", "regular")
    assert row["plus_minus"] is None
    assert row["plus_minus_games"] == 0
    assert row["games_played"] == 2  # played, just not recorded


def test_a_season_sums_the_recorded_lines_and_counts_them(client, player):
    row = _season(_detail(client, player), "1996-97", "regular")
    assert row["plus_minus"] == 7 - 2 + 4
    assert row["plus_minus_games"] == 3
    assert row["games_played"] == 3  # the did-not-play row is in neither


def test_playoffs_are_their_own_line_and_play_in_counts_nowhere(client, player):
    detail = _detail(client, player)
    assert _season(detail, "1996-97", "playoffs")["plus_minus"] == 5
    assert detail["career_playoffs"]["plus_minus"] == 5
    assert detail["career_playoffs"]["plus_minus_games"] == 1


def test_the_career_line_sums_only_the_recorded_seasons(client, player):
    career = _detail(client, player)["career_regular"]
    assert career["plus_minus"] == 9
    assert career["plus_minus_games"] == 3
    assert career["games_played"] == 5


def test_a_player_with_no_games_has_null_lines(client, session_factory):
    with session_factory() as session:
        who = add_player(session, "No", "Games")
        session.commit()
        player_id = who.id
    detail = _detail(client, player_id)
    for line in (detail["career_regular"], detail["career_playoffs"]):
        assert line["plus_minus"] is None
        assert line["plus_minus_games"] == 0


def test_a_season_that_mixes_recorded_and_unrecorded_lines_sums_the_recorded(
    client, session_factory
):
    with session_factory() as session:
        home, away = add_team(session, "AAA"), add_team(session, "BBB")
        who = add_player(session, "Mixed", "Season")
        for day, pm in ((date(1996, 10, 30), None), (date(1996, 11, 1), 6), (date(1996, 11, 3), 0)):
            game = add_game(session, home=home, away=away, when=day, season="1996-97")
            add_line(session, game=game, team=home, player=who, plus_minus=pm)
        session.commit()
        player_id = who.id
    row = _season(_detail(client, player_id), "1996-97", "regular")
    assert row["plus_minus"] == 6
    assert row["plus_minus_games"] == 2  # a recorded 0 counts; null does not
    assert row["games_played"] == 3

"""The leaders' games-rule sentence (FRONTEND-072, UI review F14).
Spec: .ai/tasks/FRONTEND-072/task.json.

Pinned contract: the top-level `rule` of GET .../leader-boards and of
GET .../leaders, which share `service._games_rule`.

- A season from 2023-24 still in progress (no champion) reads exactly
  "a player needs <minimum> games so far to qualify (the full-season rule
  is <GAMES_RULE_MINIMUM>)": no "On pace", and no team-games count. The
  full-season number is `GAMES_RULE_MINIMUM`'s, not a second 65.
- A complete season from 2023-24 keeps "65 games (NBA rule from 2023-24)".
- A season before 2023-24 keeps "70% of <T> team games, rounded up: <n>".

Arithmetic (integer ceilings): T = 10 in progress -> ceil(65 * 10 / 82) = 8,
and with the rule at 60, ceil(60 * 10 / 82) = 8. T = 66 before 2023-24 ->
ceil(66 * 70 / 100) = 47.
"""

from __future__ import annotations

from datetime import date

import pytest

from app.db import make_session_factory
from app.events import service
from tests.clear_tables import clear_tables
from tests.events.players_support import (
    add_player,
    add_team,
    make_client,
    make_players_engine,
)
from tests.events.seasons_support import Calendar, add_games, add_lines, add_result

FINALS = "NBA Finals"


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


def _rules(client, season: str) -> list[str]:
    """The `rule` of /leader-boards, then of /leaders, for `season`."""
    boards = client.get(f"/events/seasons/{season}/leader-boards")
    assert boards.status_code == 200, boards.text
    leaders = client.get(f"/events/seasons/{season}/leaders", params={"stat": "points"})
    assert leaders.status_code == 200, leaders.text
    return [boards.json()["rule"], leaders.json()["rule"]]


def _season(session_factory, *, season: str, count: int, start: date, crowned: bool) -> None:
    """AAA and OPP play `count` regular games, one player plays them all,
    and AAA wins the Finals 4-0 when `crowned`."""
    with session_factory() as session:
        team, opponent = add_team(session, "AAA"), add_team(session, "OPP")
        calendar = Calendar(start)
        games = add_games(
            session, team=team, opponent=opponent, season=season, count=count, calendar=calendar
        )
        everyone = add_player(session, "Every", "Game")
        add_lines(session, games=games, team=team, player=everyone, points=10)
        if crowned:
            for _ in range(4):
                add_result(
                    session,
                    home=team,
                    away=opponent,
                    home_won=True,
                    season=season,
                    when=calendar.next(),
                    game_type="playoffs",
                    label=FINALS,
                )
        session.commit()


def test_an_in_progress_season_says_how_many_games_a_player_needs(client, session_factory):
    """T = 10 and no champion: 8 games so far, the full-season rule 65."""
    _season(session_factory, season="2025-26", count=10, start=date(2025, 10, 21), crowned=False)

    for rule in _rules(client, "2025-26"):
        assert rule == "a player needs 8 games so far to qualify (the full-season rule is 65)"


def test_the_full_season_number_is_games_rule_minimum(client, session_factory, monkeypatch):
    """With GAMES_RULE_MINIMUM at 60 the sentence names 60 (and the minimum
    is still ceil(60 * 10 / 82) = 8): the 65 is not written a second time."""
    monkeypatch.setattr(service, "GAMES_RULE_MINIMUM", 60)
    _season(session_factory, season="2025-26", count=10, start=date(2025, 10, 21), crowned=False)

    for rule in _rules(client, "2025-26"):
        assert rule == "a player needs 8 games so far to qualify (the full-season rule is 60)"


def test_a_complete_season_keeps_its_wording(client, session_factory):
    _season(session_factory, season="2023-24", count=10, start=date(2023, 10, 24), crowned=True)

    for rule in _rules(client, "2023-24"):
        assert rule == "65 games (NBA rule from 2023-24)"


def test_a_season_before_2023_24_keeps_its_wording(client, session_factory):
    _season(session_factory, season="2022-23", count=66, start=date(2022, 10, 18), crowned=True)

    for rule in _rules(client, "2022-23"):
        assert rule == "70% of 66 team games, rounded up: 47"

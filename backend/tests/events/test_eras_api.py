"""EVENTS-026: every response about a game or a season names a team as it was
that season (its era's name and abbreviation), proved through the API.

The world (tests/events/eras_support.py) holds Seattle, stored as today's
identity (1610612760: "Oklahoma City Thunder", OKC, Western/Northwest), in
1985-86 and in 2025-26, the Lakers, the Celtics and the Rockets, with real
nba.com ids; it writes straight to the database (the loader's floor is
2003-04) and runs `sync_team_eras`. Each surface is read once for 1985-86,
where it must say "Seattle SuperSonics"/SEA, and once for 2025-26, where it
must still say "Oklahoma City Thunder"/OKC (the open era is today's
identity). GET /teams and GET /teams/{id} keep today's identity.

No response shape changes: these tests read the same fields as before.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pytest

from app.db import make_session_factory
from tests.clear_tables import clear_tables
from tests.events.eras_support import (
    LAL_NBA,
    NEW,
    OLD,
    SEA_NBA,
    SEATTLE,
    TODAY,
    World,
    build_world,
    refs,
)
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
    return make_client(session_factory)


def _get(client, url: str, **params: Any) -> Any:
    response = client.get(url, params=params)
    assert response.status_code == 200, (url, response.text)
    return response.json()


# --------------------------------------------------------------- surfaces


@dataclass(frozen=True)
class Surface:
    """One response. `named(body)` returns what it calls teams: the
    (name, abbreviation) objects of a "ref" surface, or the bare
    abbreviations of an "abbreviation" one. `finals` asks the world for an
    NBA Finals (Seattle sweeps the Lakers)."""

    kind: str
    url: Callable[[World, str], str]
    named: Callable[[Any], set]
    params: Callable[[World, str], dict[str, Any]] = lambda world, season: {}
    finals: bool = False


def _player(season: str) -> str:
    return "P3" if season == OLD else "P1"


def _leader_teams(body: dict) -> set[str]:
    return {abbr for row in body["leaders"] for abbr in row["teams"]}


def _board_teams(body: dict) -> set[str]:
    return {abbr for board in body["boards"] for row in board["leaders"] for abbr in row["teams"]}


def _season_lines(body: dict) -> set[str]:
    return {abbr for line in body["seasons"] for abbr in line["teams"]}


SURFACES: dict[str, Surface] = {
    "game detail and box score": Surface(
        "ref",
        lambda w, s: f"/events/games/{w.games[(s, 'g1')]}",
        refs,
    ),
    "recent games": Surface("ref", lambda w, s: "/events/games/recent", refs),
    "player game log": Surface(
        "ref",
        lambda w, s: f"/events/players/{w.players[_player(s)]}/games",
        refs,
    ),
    "standings": Surface("ref", lambda w, s: f"/events/seasons/{s}/standings", refs),
    "champion and runner-up": Surface(
        "ref", lambda w, s: f"/events/seasons/{s}/champion", refs, finals=True
    ),
    "season schedule": Surface("ref", lambda w, s: f"/events/seasons/{s}/schedule", refs),
    "team-season page": Surface("ref", lambda w, s: f"/events/teams/{w.sea}/seasons/{s}", refs),
    "record holders, a team in a game": Surface(
        "ref",
        lambda w, s: "/events/records/holders",
        refs,
        params=lambda w, s: {"ids": "team-most-points-game"},
    ),
    "record holders, a team in a season": Surface(
        "ref",
        lambda w, s: "/events/records/holders",
        refs,
        params=lambda w, s: {"ids": "team-best-season"},
        finals=True,
    ),
    "record holders, a player in a game": Surface(
        "ref",
        lambda w, s: "/events/records/holders",
        refs,
        params=lambda w, s: {"ids": "player-points-game"},
    ),
    "season leaders": Surface(
        "abbreviation",
        lambda w, s: f"/events/seasons/{s}/leaders",
        _leader_teams,
        params=lambda w, s: {"stat": "points"},
    ),
    "season leader boards": Surface(
        "abbreviation", lambda w, s: f"/events/seasons/{s}/leader-boards", _board_teams
    ),
    "player list, latest team": Surface(
        "abbreviation",
        lambda w, s: "/events/players",
        lambda body: {row["latest_team_abbreviation"] for row in body},
        params=lambda w, s: {"season": s, "limit": 100},
    ),
    "player page, per-season teams": Surface(
        "abbreviation",
        lambda w, s: f"/events/players/{w.players['P1']}",
        _season_lines,
    ),
}


@pytest.mark.parametrize("season", [OLD, NEW])
@pytest.mark.parametrize("surface", list(SURFACES))
def test_a_response_names_seattle_as_it_was_that_season(client, session_factory, surface, season):
    spec = SURFACES[surface]
    world = build_world(session_factory, (season,), finals=spec.finals)

    body = _get(client, spec.url(world, season), **spec.params(world, season))

    named = spec.named(body)
    name, abbreviation = SEATTLE[season]
    other_name, other_abbreviation = SEATTLE[NEW if season == OLD else OLD]
    if spec.kind == "ref":
        assert (name, abbreviation) in named, named
        assert (other_name, other_abbreviation) not in named, named
        assert not {n for n, _ in named} & {other_name}, named
    else:
        assert abbreviation in named, named
        assert other_abbreviation not in named, named


# ------------------------------------------------- both seasons in one world


def test_a_player_s_game_log_names_each_game_s_team_and_opponent_by_its_season(
    client, session_factory
):
    world = build_world(session_factory)

    p1 = _get(client, f"/events/players/{world.players['P1']}/games", limit=200)
    p4 = _get(client, f"/events/players/{world.players['P4']}/games", limit=200)

    assert {(row["season"], row["team"]["name"], row["team"]["abbreviation"]) for row in p1} == {
        (OLD, *SEATTLE[OLD]),
        (NEW, *SEATTLE[NEW]),
    }
    seen = {
        (row["season"], row["opponent"]["name"], row["opponent"]["abbreviation"])
        for row in p4
        if row["opponent"]["abbreviation"] in {"SEA", "OKC"}
    }
    assert seen == {(OLD, *SEATTLE[OLD]), (NEW, *SEATTLE[NEW])}


def test_the_player_list_gives_each_player_the_team_of_their_latest_game(client, session_factory):
    world = build_world(session_factory)

    rows = _get(client, "/events/players", limit=100)

    latest = {row["id"]: row["latest_team_abbreviation"] for row in rows}
    assert latest[world.players["P1"]] == "OKC"  # latest game: 2025-26
    assert latest[world.players["P3"]] == "SEA"  # only played in 1985-86
    assert latest[world.players["P4"]] == "LAL"


def test_a_player_page_lists_the_team_abbreviation_of_each_season(client, session_factory):
    world = build_world(session_factory)

    body = _get(client, f"/events/players/{world.players['P1']}")

    assert {(line["season"], tuple(line["teams"])) for line in body["seasons"]} == {
        (OLD, ("SEA",)),
        (NEW, ("OKC",)),
    }


def test_champion_and_runner_up_by_season(client, session_factory):
    build_world(session_factory, finals=True)

    old = _get(client, f"/events/seasons/{OLD}/champion")
    new = _get(client, f"/events/seasons/{NEW}/champion")

    assert (old["champion"]["name"], old["champion"]["abbreviation"]) == SEATTLE[OLD]
    assert (new["champion"]["name"], new["champion"]["abbreviation"]) == SEATTLE[NEW]
    for body in (old, new):
        assert (body["runner_up"]["name"], body["runner_up"]["abbreviation"]) == (
            "Los Angeles Lakers",
            "LAL",
        )
        assert body["result"] == "4-0"


def test_each_team_record_holder_is_named_by_the_season_of_its_game_or_season(
    client, session_factory
):
    world = build_world(session_factory, finals=True)

    games = _get(client, "/events/records/holders", ids="team-most-points-game")["holders"][
        "team-most-points-game"
    ]
    seasons = _get(client, "/events/records/holders", ids="team-best-season")["holders"][
        "team-best-season"
    ]

    by_game = {entry["game"]["id"]: entry["team"] for entry in games["top"]}
    old, new = by_game[world.games[(OLD, "g1")]], by_game[world.games[(NEW, "g1")]]
    assert (old["name"], old["abbreviation"]) == SEATTLE[OLD]
    assert (new["name"], new["abbreviation"]) == SEATTLE[NEW]
    by_season = {entry["season"]: entry["team"] for entry in seasons["top"] if entry["rank"] == 1}
    assert (by_season[OLD]["name"], by_season[OLD]["abbreviation"]) == SEATTLE[OLD]
    assert (by_season[NEW]["name"], by_season[NEW]["abbreviation"]) == SEATTLE[NEW]


def test_a_player_game_record_names_the_team_and_the_opponent_by_the_game_s_season(
    client, session_factory
):
    world = build_world(session_factory)

    top = _get(client, "/events/records/holders", ids="player-points-game")["holders"][
        "player-points-game"
    ]["top"]

    by_game = {entry["game"]["id"]: entry for entry in top}
    old = by_game[world.games[(OLD, "g1")]]  # P3's 60 for Seattle
    new = by_game[world.games[(NEW, "g1")]]  # P1's 50 for Seattle
    lakers_in_old = by_game[world.games[(OLD, "g2")]]  # P4's 40 against Seattle
    assert (old["team"]["name"], old["team"]["abbreviation"]) == SEATTLE[OLD]
    assert (new["team"]["name"], new["team"]["abbreviation"]) == SEATTLE[NEW]
    assert lakers_in_old["team"]["abbreviation"] == "LAL"
    assert lakers_in_old["game"]["opponent_abbreviation"] == "SEA"


# --------------------------------------------------------------- standings


def _division_rows(body: dict) -> dict[str, tuple[str, str, str]]:
    """abbreviation -> (name, conference, division)."""
    return {
        row["team"]["abbreviation"]: (
            row["team"]["name"],
            conference["conference"],
            division["division"],
        )
        for conference in body["conferences"]
        for division in conference["divisions"]
        for row in division["teams"]
    }


def test_1985_86_standings_group_by_that_season_s_conferences_and_divisions(
    client, session_factory
):
    build_world(session_factory, (OLD,))

    rows = _division_rows(_get(client, f"/events/seasons/{OLD}/standings"))

    assert rows == {
        "SEA": ("Seattle SuperSonics", "Western", "Pacific"),
        "LAL": ("Los Angeles Lakers", "Western", "Pacific"),
        "HOU": ("Houston Rockets", "Western", "Midwest"),  # stored: Southwest
        "BOS": ("Boston Celtics", "Eastern", "Atlantic"),
    }


def test_2025_26_standings_group_by_today_s_divisions(client, session_factory):
    build_world(session_factory, (NEW,))

    rows = _division_rows(_get(client, f"/events/seasons/{NEW}/standings"))

    assert rows == {
        "OKC": ("Oklahoma City Thunder", "Western", "Northwest"),
        "LAL": ("Los Angeles Lakers", "Western", "Pacific"),
        "HOU": ("Houston Rockets", "Western", "Southwest"),
        "BOS": ("Boston Celtics", "Eastern", "Atlantic"),
    }


def test_the_2025_26_standings_response_is_what_it_was_before_the_change(client, session_factory):
    """GOLDEN_STANDINGS_2025_26 was captured from the code before EVENTS-026
    (team ids replaced by abbreviations, since the ids are the database's)."""
    world = build_world(session_factory, (NEW,))
    abbreviation_of = {db_id: TODAY[nba][1] for nba, db_id in world.teams.items()}

    body = _get(client, f"/events/seasons/{NEW}/standings")
    for conference in body["conferences"]:
        for division in conference["divisions"]:
            for row in division["teams"]:
                row["team"]["id"] = abbreviation_of[row["team"]["id"]]

    assert json.dumps(body, separators=(",", ":")) == json.dumps(
        json.loads(GOLDEN_STANDINGS_2025_26), separators=(",", ":")
    )


# ------------------------------------------------------ what keeps today's


def test_the_team_routes_keep_today_s_identity(client, session_factory):
    world = build_world(session_factory)

    teams = {row["nba_team_id"]: row for row in _get(client, "/events/teams")}
    one = _get(client, f"/events/teams/{world.sea}")

    for body in (teams[SEA_NBA], one):
        assert (body["name"], body["abbreviation"], body["conference"], body["division"]) == (
            "Oklahoma City Thunder",
            "OKC",
            "Western",
            "Northwest",
        )
    assert teams[LAL_NBA]["name"] == "Los Angeles Lakers"
    assert "Seattle SuperSonics" not in {row["name"] for row in teams.values()}


def test_building_a_world_does_not_change_the_stored_team_row(client, session_factory):
    from sqlalchemy import select

    from app.events.models import Team

    build_world(session_factory)

    with session_factory() as session:
        team = session.scalars(select(Team).where(Team.nba_team_id == SEA_NBA)).one()
        assert (team.name, team.abbreviation) == ("Oklahoma City Thunder", "OKC")


GOLDEN_STANDINGS_2025_26 = """
{"season":"2025-26","tie_break":"Win percentage, then wins, then team name (NBA tie-breakers not applied)","conferences":[{"conference":"Eastern","divisions":[{"division":"Atlantic","teams":[{"wins":0,"losses":1,"home_wins":0,"home_losses":0,"away_wins":0,"away_losses":1,"team":{"id":"BOS","name":"Boston Celtics","abbreviation":"BOS"},"win_pct":0.0,"games_behind":0.0}]}]},{"conference":"Western","divisions":[{"division":"Northwest","teams":[{"wins":4,"losses":0,"home_wins":2,"home_losses":0,"away_wins":2,"away_losses":0,"team":{"id":"OKC","name":"Oklahoma City Thunder","abbreviation":"OKC"},"win_pct":1.0,"games_behind":0.0}]},{"division":"Pacific","teams":[{"wins":0,"losses":2,"home_wins":0,"home_losses":1,"away_wins":0,"away_losses":1,"team":{"id":"LAL","name":"Los Angeles Lakers","abbreviation":"LAL"},"win_pct":0.0,"games_behind":3.0}]},{"division":"Southwest","teams":[{"wins":0,"losses":1,"home_wins":0,"home_losses":1,"away_wins":0,"away_losses":0,"team":{"id":"HOU","name":"Houston Rockets","abbreviation":"HOU"},"win_pct":0.0,"games_behind":2.5}]}]}]}
"""

"""Tests for GET /events/players/{player_id}/seasons/{season}/ranks
(FRONTEND-073, the player page's season card). Spec:
.ai/tasks/FRONTEND-073/task.json.

Pinned contract (extra fields are not tolerated, the body is this shape):

- `{season, points, rebounds, assists, field_goal_pct}`; each stat is
  `{value, rank}`, from the player's `regular` line of that season.
- `value`: points, rebounds and assists are the per-game average to one
  place; field_goal_pct is made / attempted, a 0-1 fraction to three
  places (ShootingOut's rule), null with no attempt.
- `rank`: the player's competition rank (ties share it, the next rank
  skips) among the players who qualify for that stat in that season,
  ranked by the exact value, under the rule the season's leader boards use
  (GET /events/seasons/{season}/leader-boards): the games rule, and for
  field_goal_pct also its made minimum and at least one attempt. Null when
  the player does not qualify. A qualified player's rank therefore agrees
  with their place on the matching leader board.
- 404 for an unknown player, or a player with no played regular-season
  line that season (none at all, playoffs only, or did-not-plays only).
  422 for a malformed season (the standings route's season pattern).
- At most two SQL statements whatever the season's size.

The season, 2025-26 (in progress, no Finals): OPP plays AAA six times and
BBB four, so T = 10 team games: the games minimum is ceil(65 * 10 / 82) = 8
and the field-goal minimum ceil(300 * 10 / 82) = 37. Under the pre-2023-24
rule (2019-20, same games), the games minimum is 70 % of 10 = 7.

Regular season, per game (playoff and play-in lines are huge and never
count):

    player    games  PTS          REB  AST  FG (season)
    traded    10     20           5    6    8/16  -> 80/160 = .500
    twin      10     20           2    1    7/19  -> 70/190 = .368
    nine       9     11           4    2    5/10  -> 45/90  = .500
    eight      8     10.375       9    3    5/5   -> 40/40  = 1.000
    few_made  10     6            7    4    3/3   -> 30/30  (30 < 37)
    seven      7     50           12   10   10/10 -> 70/70  (7 games)

In 2025-26 (minimum 8): PTS traded 1, twin 1 (tie), nine 3, eight 4,
few_made 5; REB eight 1, few_made 2, traded 3, nine 4, twin 5; AST traded 1,
few_made 2, eight 3, nine 4, twin 5; FG% eight 1, traded 2, nine 2 (tie),
twin 4, few_made null (made minimum); seven null everywhere (games).
"""

from __future__ import annotations

from datetime import date

import pytest

from app.db import make_session_factory
from app.events.record_totals import rebuild_record_totals
from app.main import app
from tests.clear_tables import clear_tables
from tests.events.players_support import (
    add_line,
    add_player,
    add_team,
    make_client,
    make_players_engine,
)
from tests.events.seasons_support import Calendar, add_games, add_lines, statements_for

ROUTE = "/events/players/{player_id}/seasons/{season}/ranks"
OPENAPI_PATH = "/events/players/{player_id}/seasons/{season}/ranks"
STATS = ("points", "rebounds", "assists", "field_goal_pct")
SEASON = "2025-26"
OLD_RULE_SEASON = "2019-20"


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


def _build(session_factory, season: str) -> dict[str, int]:
    """The module docstring's season, stored and with its record totals
    rebuilt (as every load path does). Returns the ids by name."""
    start = int(season[:4])
    with session_factory() as session:
        aaa, bbb, opp = add_team(session, "AAA"), add_team(session, "BBB"), add_team(session, "OPP")
        calendar = Calendar(date(start, 10, 21))
        with_a = add_games(
            session, team=aaa, opponent=opp, season=season, count=6, calendar=calendar
        )
        with_b = add_games(
            session, team=bbb, opponent=opp, season=season, count=4, calendar=calendar
        )
        everything = with_a + with_b
        playoffs = add_games(
            session,
            team=aaa,
            opponent=opp,
            season=season,
            count=3,
            calendar=calendar,
            game_type="playoffs",
        )
        (play_in,) = add_games(
            session,
            team=aaa,
            opponent=opp,
            season=season,
            count=1,
            calendar=calendar,
            game_type="play-in",
        )
        huge = {
            "points": 99,
            "rebounds": 40,
            "assists": 40,
            "field_goals_made": 50,
            "field_goals_attempted": 50,
        }

        def line(points, rebounds, assists, made, attempted):
            return {
                "points": points,
                "rebounds": rebounds,
                "assists": assists,
                "field_goals_made": made,
                "field_goals_attempted": attempted,
            }

        traded = add_player(session, "Traded", "Guard")
        add_lines(session, games=with_a, team=aaa, player=traded, **line(20, 5, 6, 8, 16))
        add_lines(session, games=with_b, team=bbb, player=traded, **line(20, 5, 6, 8, 16))
        add_lines(session, games=playoffs + [play_in], team=aaa, player=traded, **huge)

        twin = add_player(session, "Twin", "Scorer")
        add_lines(session, games=everything, team=opp, player=twin, **line(20, 2, 1, 7, 19))

        nine = add_player(session, "Nine", "Games")
        add_lines(session, games=everything[:9], team=opp, player=nine, **line(11, 4, 2, 5, 10))

        eight = add_player(session, "Eight", "Games")
        # 3 x 11 + 5 x 10 = 83 points in 8 games: 10.375, shown 10.4.
        add_lines(session, games=everything[:3], team=opp, player=eight, **line(11, 9, 3, 5, 5))
        add_lines(session, games=everything[3:8], team=opp, player=eight, **line(10, 9, 3, 5, 5))
        add_lines(
            session,
            games=everything[8:],
            team=opp,
            player=eight,
            seconds_played=None,
            dnp_reason="DNP - Injury/Illness",
        )

        few_made = add_player(session, "Few", "Made")
        add_lines(session, games=everything, team=opp, player=few_made, **line(6, 7, 4, 3, 3))

        seven = add_player(session, "Seven", "Games")
        add_lines(session, games=everything[:7], team=opp, player=seven, **line(50, 12, 10, 10, 10))
        add_lines(session, games=playoffs, team=opp, player=seven, **huge)

        playoffs_only = add_player(session, "Playoffs", "Only")
        add_lines(session, games=playoffs, team=aaa, player=playoffs_only, **line(30, 5, 5, 9, 18))

        benched = add_player(session, "Always", "Benched")
        for game in everything:
            add_line(
                session,
                game=game,
                team=opp,
                player=benched,
                seconds_played=None,
                dnp_reason="DNP - Coach's Decision",
            )

        rebuild_record_totals(session)
        session.commit()
        return {
            "traded": traded.id,
            "twin": twin.id,
            "nine": nine.id,
            "eight": eight.id,
            "few_made": few_made.id,
            "seven": seven.id,
            "playoffs_only": playoffs_only.id,
            "benched": benched.id,
        }


@pytest.fixture()
def players(session_factory):
    return _build(session_factory, SEASON)


def _ranks(client, player_id: int, season: str = SEASON) -> dict:
    response = client.get(ROUTE.format(player_id=player_id, season=season))
    assert response.status_code == 200, response.text
    return response.json()


def _rank_of(client, player_id: int, stat: str, season: str = SEASON) -> int | None:
    return _ranks(client, player_id, season)[stat]["rank"]


# ------------------------------------------------------------------- shape


def test_the_body_is_the_season_and_four_stats_each_a_value_and_a_rank(client, players):
    body = _ranks(client, players["traded"])

    assert set(body) == {"season", *STATS}
    assert body["season"] == SEASON
    for stat in STATS:
        assert set(body[stat]) == {"value", "rank"}, body[stat]


def test_the_values_are_the_regular_season_per_game_averages_and_fg_fraction(client, players):
    """traded's playoff and play-in lines (99 points) do not count."""
    body = _ranks(client, players["traded"])

    assert body["points"]["value"] == 20.0
    assert body["rebounds"]["value"] == 5.0
    assert body["assists"]["value"] == 6.0
    assert body["field_goal_pct"]["value"] == 0.5


def test_an_average_is_rounded_to_one_place_and_a_fraction_to_three(client, players):
    assert _ranks(client, players["eight"])["points"]["value"] == 10.4
    assert _ranks(client, players["twin"])["field_goal_pct"]["value"] == 0.368


# ------------------------------------------------------------------- ranks


def test_points_rank_among_qualified_players_ties_share_and_the_next_skips(client, players):
    ids = players

    ranks = {
        name: _rank_of(client, ids[name], "points")
        for name in ("traded", "twin", "nine", "eight", "few_made")
    }

    assert ranks == {"traded": 1, "twin": 1, "nine": 3, "eight": 4, "few_made": 5}


def test_rebounds_and_assists_rank_by_their_own_averages(client, players):
    ids = players
    names = ("traded", "twin", "nine", "eight", "few_made")

    rebounds = {name: _rank_of(client, ids[name], "rebounds") for name in names}
    assists = {name: _rank_of(client, ids[name], "assists") for name in names}

    assert rebounds == {"eight": 1, "few_made": 2, "traded": 3, "nine": 4, "twin": 5}
    assert assists == {"traded": 1, "few_made": 2, "eight": 3, "nine": 4, "twin": 5}


def test_a_player_short_of_the_games_minimum_has_null_ranks_and_keeps_values(client, players):
    """seven has 7 games, the minimum is 8; their 50 a game would lead."""
    body = _ranks(client, players["seven"])

    assert [body[stat]["rank"] for stat in STATS] == [None, None, None, None]
    assert body["points"]["value"] == 50.0
    assert body["rebounds"]["value"] == 12.0
    assert body["assists"]["value"] == 10.0
    assert body["field_goal_pct"]["value"] == 1.0
    # Their absence does not push anyone down.
    assert _rank_of(client, players["traded"], "points") == 1


def test_field_goal_pct_needs_the_made_minimum_besides_the_games(client, players):
    """37 made (on pace for 300): few_made's 30 are short, though they play
    every game; eight 1.000; traded and nine tie at .500; twin .368."""
    ids = players
    names = ("eight", "traded", "nine", "twin", "few_made")

    ranks = {name: _rank_of(client, ids[name], "field_goal_pct") for name in names}

    assert ranks == {"eight": 1, "traded": 2, "nine": 2, "twin": 4, "few_made": None}
    few = _ranks(client, ids["few_made"])
    assert few["field_goal_pct"]["value"] == 1.0
    assert few["points"]["rank"] == 5


def test_the_pre_2023_24_rule_applies_to_an_older_season(client, session_factory):
    """2019-20: 70 % of 10 team games, 7: seven now qualifies and leads."""
    ids = _build(session_factory, OLD_RULE_SEASON)

    body = _ranks(client, ids["seven"], OLD_RULE_SEASON)

    assert body["points"]["rank"] == 1
    assert body["rebounds"]["rank"] == 1
    assert body["assists"]["rank"] == 1
    # 70 made of 70 ties eight's 40 of 40.
    assert body["field_goal_pct"]["rank"] == 1
    assert _rank_of(client, ids["eight"], "field_goal_pct", OLD_RULE_SEASON) == 1
    assert _rank_of(client, ids["traded"], "points", OLD_RULE_SEASON) == 2


@pytest.mark.parametrize("season", [SEASON, OLD_RULE_SEASON])
def test_a_rank_agrees_with_the_leader_boards(client, session_factory, season):
    """Every qualified player is on the matching board (limit 10 holds them
    all) and nobody else is; a rank is one more than the number of board
    leaders with a strictly greater value."""
    ids = _build(session_factory, season)
    response = client.get(f"/events/seasons/{season}/leader-boards", params={"limit": 10})
    assert response.status_code == 200, response.text
    boards = {board["stat"]: board["leaders"] for board in response.json()["boards"]}
    names = ("traded", "twin", "nine", "eight", "few_made", "seven")

    for stat in STATS:
        leaders = boards[stat]
        on_board = {row["player_id"] for row in leaders}
        for name in names:
            body = _ranks(client, ids[name], season)
            rank = body[stat]["rank"]
            if ids[name] in on_board:
                value = next(row["value"] for row in leaders if row["player_id"] == ids[name])
                above = sum(1 for row in leaders if row["value"] > value)
                assert rank == above + 1, (stat, name, body)
            else:
                assert rank is None, (stat, name, body)


# --------------------------------------------------------------------- 404s


def test_an_unknown_player_is_a_404(client, players):
    response = client.get(ROUTE.format(player_id=999_999_999, season=SEASON))

    assert response.status_code == 404


@pytest.mark.parametrize("name", ["playoffs_only", "benched"])
def test_a_player_with_no_played_regular_line_that_season_is_a_404(client, players, name):
    response = client.get(ROUTE.format(player_id=players[name], season=SEASON))

    assert response.status_code == 404


def test_a_season_the_player_did_not_play_is_a_404(client, players):
    response = client.get(ROUTE.format(player_id=players["traded"], season="2024-25"))

    assert response.status_code == 404


@pytest.mark.parametrize("season", ["2025", "2025-2026", "25-26"])
def test_a_malformed_season_is_a_422(client, players, season):
    response = client.get(ROUTE.format(player_id=players["traded"], season=season))

    assert response.status_code == 422


# ---------------------------------------------------------- the statements


def test_at_most_two_statements_whatever_the_season_s_size(engine, client, players):
    url = ROUTE.format(player_id=players["traded"], season=SEASON)

    statements = statements_for(engine, client, url)

    assert len(statements) <= 2, statements


def test_the_route_is_in_the_openapi_document():
    paths = app.openapi()["paths"]

    assert "get" in paths.get(OPENAPI_PATH, {})

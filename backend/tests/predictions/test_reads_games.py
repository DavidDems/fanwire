"""PREDICTIONS-005: GET /predictions/games and /games/{nba_game_id}.

The list reads a season's games through app.events.service.season_schedule
(404 "Season or team not found" for an unknown season or team, 422 when
date_from is after date_to), in the schedule's order, leaving out games with
an undecided team. One game reads through game_outcomes: 404 "Game not
found" when absent or undecided.

Each PredictionGameOut: lock_at; state open / locked / void / settled from
the database clock (now() < lock_at; before lock_at + 96 h; at or after it;
final); our_prediction the featured model's non-void prediction;
points_if_correct from SCORING_RULE at p and 1 - p ({10, 10} without one);
my_pick the caller's non-void pick, null for a guest; community null before
the lock, then the split of the game's non-void picks by active users,
rounded to 4 places, null at 0 picks.
"""

from __future__ import annotations

import itertools
from datetime import UTC, datetime, timedelta

import pytest

from tests.predictions import db_clock, support

GAME = 22600501
# 2027-01-15 19:30 US Eastern (EST) is 2027-01-16T00:30Z.
STARTS = datetime(2027, 1, 15, 19, 30)
LOCK = datetime(2027, 1, 16, 0, 30, tzinfo=UTC)
EARLY = LOCK - timedelta(days=1)
VOID_AFTER = timedelta(hours=96)
SECOND = timedelta(seconds=1)
SEASON = "2026-27"

_GAME_KEYS = {
    "nba_game_id",
    "season",
    "lock_at",
    "state",
    "our_prediction",
    "points_if_correct",
    "my_pick",
    "community",
}


def _schedule(world, game=GAME, starts=STARTS, **kwargs) -> None:
    kwargs.setdefault("home", world.home)
    kwargs.setdefault("away", world.away)
    support.add_scheduled(world.engine, game, starts, **kwargs)


def _predict(world, prob: str, *, game=GAME, model_id=None, status="open") -> int:
    return support.add_prediction(
        world.engine,
        model_id=model_id or world.model_id,
        nba_game_id=game,
        home=world.home,
        away=world.away,
        tipoff_at=LOCK,
        home_win_prob=prob,
        status=status,
    )


def _pick(world, user, *, side="home", status="open", game=GAME) -> int:
    team = world.home if side == "home" else world.away
    return support.add_pick(
        world.engine,
        user_id=user.id,
        nba_game_id=game,
        team_id=team,
        side=side,
        status=status,
        updated_at=EARLY - timedelta(days=1),
    )


def _instant(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _one(api, game=GAME, **kwargs):
    response = api.get(f"/predictions/games/{game}", **kwargs)
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == _GAME_KEYS
    return body


# ------------------------------------------------------------- the states


@pytest.mark.parametrize(
    ("at", "state"),
    [
        (LOCK - SECOND, "open"),
        (LOCK, "locked"),
        (LOCK + SECOND, "locked"),
        (LOCK + VOID_AFTER - SECOND, "locked"),
        (LOCK + VOID_AFTER, "void"),
        (LOCK + VOID_AFTER + timedelta(days=3), "void"),
    ],
    ids=["before", "at_lock", "after_lock", "before_void", "at_void", "after_void"],
)
def test_the_state_follows_the_database_clock(reads_world, reads_api, at, state):
    _schedule(reads_world)
    body = _one(reads_api, at=at)
    assert body["state"] == state
    assert body["nba_game_id"] == GAME
    assert body["season"] == SEASON
    assert _instant(body["lock_at"]) == LOCK


def test_a_time_tbd_game_locks_at_midnight_eastern(reads_world, reads_api):
    _schedule(reads_world, starts=datetime(2027, 3, 14), time_tbd=True)
    lock = datetime(2027, 3, 14, 5, 0, tzinfo=UTC)
    assert _instant(_one(reads_api, at=lock - SECOND)["lock_at"]) == lock
    assert _one(reads_api, at=lock - SECOND)["state"] == "open"
    assert _one(reads_api, at=lock)["state"] == "locked"


@pytest.mark.parametrize("at", [EARLY, LOCK + VOID_AFTER + timedelta(days=1)])
def test_a_final_game_is_settled_whatever_the_clock(reads_world, reads_api, at):
    _schedule(reads_world)
    support.add_final(
        reads_world.engine, GAME, STARTS, home=reads_world.home, away=reads_world.away
    )
    assert _one(reads_api, at=at)["state"] == "settled"


def test_a_final_game_with_no_schedule_row_is_readable(reads_world, reads_api):
    support.add_final(
        reads_world.engine, GAME, STARTS, home=reads_world.home, away=reads_world.away
    )
    body = _one(reads_api, at=EARLY)
    assert body["state"] == "settled"
    assert _instant(body["lock_at"]) == LOCK


# ------------------------------------------------------ prediction and points


@pytest.mark.parametrize(
    ("prob", "points"),
    [("0.4000", {"home": 12, "away": 10}), ("0.7000", {"home": 10, "away": 14})],
)
def test_our_prediction_and_points_if_correct(reads_world, reads_api, prob, points):
    _schedule(reads_world)
    _predict(reads_world, prob)
    body = _one(reads_api, at=EARLY)
    prediction = body["our_prediction"]
    assert prediction["model_key"] == "elo-v1"
    assert prediction["home_win_prob"] == float(prob)
    assert prediction["expected_margin"] == 2.5
    assert _instant(prediction["computed_at"]).tzinfo is not None
    assert body["points_if_correct"] == points


def test_without_a_prediction_both_sides_are_worth_10(reads_world, reads_api):
    _schedule(reads_world)
    body = _one(reads_api, at=EARLY)
    assert body["our_prediction"] is None
    assert body["points_if_correct"] == {"home": 10, "away": 10}


def test_a_void_or_unfeatured_prediction_is_not_ours(reads_world, reads_api):
    _schedule(reads_world)
    _predict(reads_world, "0.3000", status="void")
    other = support.add_model(reads_world.engine, "other-v1", featured=False)
    _predict(reads_world, "0.2000", model_id=other)
    body = _one(reads_api, at=EARLY)
    assert body["our_prediction"] is None
    assert body["points_if_correct"] == {"home": 10, "away": 10}


def test_the_featured_live_prediction_wins_over_a_void_one(reads_world, reads_api):
    _schedule(reads_world)
    _predict(reads_world, "0.3000", status="void")
    _predict(reads_world, "0.4000")
    body = _one(reads_api, at=EARLY)
    assert body["our_prediction"]["home_win_prob"] == 0.4
    assert body["points_if_correct"] == {"home": 12, "away": 10}


# ----------------------------------------------------------------- my_pick


def test_my_pick_is_the_callers_live_pick(reads_world, reads_api):
    _schedule(reads_world)
    picker = support.add_member(reads_world.engine, "picker")
    pick_id = _pick(reads_world, picker, side="away")
    body = _one(reads_api, at=EARLY, as_=picker)
    mine = body["my_pick"]
    assert mine["id"] == pick_id
    assert mine["side"] == "away"
    assert mine["picked_team_id"] == reads_world.away
    assert mine["status"] == "open"
    assert mine["nba_game_id"] == GAME
    assert mine["game_date"] == "2027-01-15"


def test_my_pick_is_null_for_a_guest(reads_world, reads_api):
    _schedule(reads_world)
    picker = support.add_member(reads_world.engine, "picker")
    _pick(reads_world, picker)
    assert _one(reads_api, at=EARLY, as_=None)["my_pick"] is None
    assert _one(reads_api, at=LOCK, as_=None)["my_pick"] is None


def test_a_void_pick_is_not_my_pick(reads_world, reads_api):
    _schedule(reads_world)
    picker = support.add_member(reads_world.engine, "picker")
    _pick(reads_world, picker, status="void")
    assert _one(reads_api, at=EARLY, as_=picker)["my_pick"] is None

    live = _pick(reads_world, picker, side="away")
    assert _one(reads_api, at=EARLY, as_=picker)["my_pick"]["id"] == live


def test_a_settled_pick_is_still_my_pick(reads_world, reads_api):
    _schedule(reads_world)
    support.add_final(
        reads_world.engine, GAME, STARTS, home=reads_world.home, away=reads_world.away
    )
    picker = support.add_member(reads_world.engine, "picker")
    pick_id = _pick(reads_world, picker, status="won")
    mine = _one(reads_api, at=LOCK + timedelta(hours=4), as_=picker)["my_pick"]
    assert mine["id"] == pick_id
    assert mine["status"] == "won"


# --------------------------------------------------------------- community


_FANS = itertools.count(1)


def _crowd(world, sides: list[str], *, status="open") -> list:
    users = []
    for side in sides:
        user = support.add_member(world.engine, f"fan{next(_FANS)}")
        _pick(world, user, side=side, status=status)
        users.append(user)
    return users


def test_community_is_null_before_the_lock(reads_world, reads_api):
    _schedule(reads_world)
    _crowd(reads_world, ["home", "home", "away"])
    assert _one(reads_api, at=LOCK - SECOND)["community"] is None


def test_community_after_the_lock_leaves_out_void_and_deactivated(reads_world, reads_api):
    _schedule(reads_world)
    _crowd(reads_world, ["home", "home", "away"])
    _crowd(reads_world, ["home", "away"], status="void")
    gone = support.add_member(reads_world.engine, "gone", deactivated=True)
    _pick(reads_world, gone, side="home")
    body = _one(reads_api, at=LOCK)
    assert body["community"] == {"home_share": 0.6667, "away_share": 0.3333, "picks": 3}


def test_community_counts_settled_picks_on_a_final_game(reads_world, reads_api):
    _schedule(reads_world)
    support.add_final(
        reads_world.engine, GAME, STARTS, home=reads_world.home, away=reads_world.away
    )
    _crowd(reads_world, ["home"], status="won")
    _crowd(reads_world, ["away", "away", "away", "away", "away", "away"], status="lost")
    body = _one(reads_api, at=LOCK + timedelta(hours=4))
    assert body["community"] == {"home_share": 0.1429, "away_share": 0.8571, "picks": 7}


def test_community_is_null_at_zero_picks(reads_world, reads_api):
    _schedule(reads_world)
    assert _one(reads_api, at=LOCK)["community"] is None


def test_community_is_null_when_every_pick_is_void_or_deactivated(reads_world, reads_api):
    _schedule(reads_world)
    _crowd(reads_world, ["home", "away"], status="void")
    gone = support.add_member(reads_world.engine, "gone", deactivated=True)
    _pick(reads_world, gone, side="home")
    assert _one(reads_api, at=LOCK)["community"] is None


def test_community_counts_only_its_own_game(reads_world, reads_api):
    _schedule(reads_world)
    _schedule(reads_world, game=GAME + 1)
    _crowd(reads_world, ["home"])
    fan = support.add_member(reads_world.engine, "elsewhere")
    _pick(reads_world, fan, side="away", game=GAME + 1)
    assert _one(reads_api, at=LOCK)["community"] == {
        "home_share": 1.0,
        "away_share": 0.0,
        "picks": 1,
    }


# ---------------------------------------------------------------- one game


def test_an_unknown_game_is_404(reads_world, reads_api):
    response = reads_api.get(f"/predictions/games/{GAME}", at=EARLY)
    assert response.status_code == 404
    assert response.json() == {"detail": "Game not found"}


@pytest.mark.parametrize("undecided", ["home", "away", "both"])
def test_a_game_with_an_undecided_team_is_404(reads_world, reads_api, undecided):
    _schedule(
        reads_world,
        home=None if undecided in ("home", "both") else reads_world.home,
        away=None if undecided in ("away", "both") else reads_world.away,
    )
    response = reads_api.get(f"/predictions/games/{GAME}", at=EARLY)
    assert response.status_code == 404
    assert response.json() == {"detail": "Game not found"}


# ---------------------------------------------------------------- the list


def _list(api, query: str, **kwargs):
    response = api.get(f"/predictions/games?{query}", **kwargs)
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == {"games"}
    return body["games"]


def _week(world) -> None:
    """Five games of 2026-27 and one of 2025-26, out of id order by date."""
    _schedule(world, game=GAME + 3, starts=datetime(2027, 1, 14, 19, 0))
    _schedule(world, game=GAME + 1, starts=datetime(2027, 1, 15, 19, 30))
    _schedule(world, game=GAME, starts=datetime(2027, 1, 15, 19, 30))
    _schedule(world, game=GAME + 2, starts=datetime(2027, 1, 16, 12, 0))
    _schedule(world, game=GAME + 4, starts=datetime(2027, 1, 17, 20, 0), home=None)
    _schedule(world, game=GAME + 9, starts=datetime(2026, 1, 15, 19, 0), season="2025-26")


def test_the_list_is_in_schedule_order_without_undecided_games(reads_world, reads_api):
    _week(reads_world)
    games = _list(reads_api, f"season={SEASON}", at=EARLY)
    assert [g["nba_game_id"] for g in games] == [GAME + 3, GAME, GAME + 1, GAME + 2]
    assert all(set(g) == _GAME_KEYS for g in games)
    assert all(g["season"] == SEASON for g in games)


def test_the_list_includes_played_games_as_settled(reads_world, reads_api):
    _week(reads_world)
    support.add_result(
        reads_world.engine,
        GAME + 3,
        datetime(2027, 1, 14, 19, 0),
        home=reads_world.home,
        away=reads_world.away,
        home_score=101,
        away_score=99,
    )
    games = _list(reads_api, f"season={SEASON}", at=LOCK)
    states = {g["nba_game_id"]: g["state"] for g in games}
    assert states == {GAME + 3: "settled", GAME: "locked", GAME + 1: "locked", GAME + 2: "open"}


def test_the_list_takes_an_inclusive_date_window(reads_world, reads_api):
    _week(reads_world)
    games = _list(reads_api, f"season={SEASON}&date_from=2027-01-15&date_to=2027-01-15", at=EARLY)
    assert [g["nba_game_id"] for g in games] == [GAME, GAME + 1]
    games = _list(reads_api, f"season={SEASON}&date_from=2027-01-15", at=EARLY)
    assert [g["nba_game_id"] for g in games] == [GAME, GAME + 1, GAME + 2]
    games = _list(reads_api, f"season={SEASON}&date_to=2027-01-14", at=EARLY)
    assert [g["nba_game_id"] for g in games] == [GAME + 3]


def test_the_list_filters_by_team(reads_world, reads_api):
    _week(reads_world)
    third = support.add_team(reads_world.engine, 1610612747, "Lakers", "LAL")
    _schedule(reads_world, game=GAME + 5, starts=datetime(2027, 1, 18, 19, 0), home=third)
    games = _list(reads_api, f"season={SEASON}&team_id={third}", at=EARLY)
    assert [g["nba_game_id"] for g in games] == [GAME + 5]


def test_a_known_team_with_no_games_in_the_window_is_an_empty_list(reads_world, reads_api):
    _week(reads_world)
    third = support.add_team(reads_world.engine, 1610612747, "Lakers", "LAL")
    assert _list(reads_api, f"season={SEASON}&team_id={third}", at=EARLY) == []


def test_an_unknown_season_is_404(reads_world, reads_api):
    _week(reads_world)
    response = reads_api.get("/predictions/games?season=2030-31", at=EARLY)
    assert response.status_code == 404
    assert response.json() == {"detail": "Season or team not found"}


def test_an_unknown_team_is_404(reads_world, reads_api):
    _week(reads_world)
    response = reads_api.get(f"/predictions/games?season={SEASON}&team_id=999999", at=EARLY)
    assert response.status_code == 404
    assert response.json() == {"detail": "Season or team not found"}


def test_date_from_after_date_to_is_422(reads_world, reads_api):
    _week(reads_world)
    response = reads_api.get(
        f"/predictions/games?season={SEASON}&date_from=2027-01-16&date_to=2027-01-15", at=EARLY
    )
    assert response.status_code == 422


def test_every_listed_game_reads_the_same_alone(reads_world, reads_api):
    _week(reads_world)
    picker = support.add_member(reads_world.engine, "picker")
    _predict(reads_world, "0.4000")
    _pick(reads_world, picker, side="away")
    _crowd(reads_world, ["home", "away", "away"])
    db_clock.set_clock(reads_world.engine, LOCK)
    games = _list(reads_api, f"season={SEASON}", as_=picker)
    for game in games:
        assert _one(reads_api, game["nba_game_id"], as_=picker) == game
    by_id = {g["nba_game_id"]: g for g in games}
    assert by_id[GAME]["my_pick"]["side"] == "away"
    assert by_id[GAME]["community"] == {"home_share": 0.25, "away_share": 0.75, "picks": 4}
    assert by_id[GAME]["points_if_correct"] == {"home": 12, "away": 10}
    assert by_id[GAME + 1]["my_pick"] is None
    assert by_id[GAME + 1]["community"] is None


def test_the_list_needs_no_caller(reads_world, reads_api):
    _week(reads_world)
    games = _list(reads_api, f"season={SEASON}", at=EARLY, as_=None)
    assert all(g["my_pick"] is None for g in games)


def test_another_season_lists_only_its_own_games(reads_world, reads_api):
    _week(reads_world)
    games = _list(reads_api, "season=2025-26", at=datetime(2026, 1, 1, 12, tzinfo=UTC))
    assert [g["nba_game_id"] for g in games] == [GAME + 9]

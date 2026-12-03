"""PREDICTIONS-005: GET /predictions/leaderboards, the boards' rules.

board=points ranks by the ledger's sum in the period; board=beat_model by
won - lost over settled picks with model_prob < 0.5 (no prediction, or
exactly 0.5, does not count), season only. period=month takes YYYY-MM and
counts picks whose game_date is in that month; period=season takes YYYY-YY
with consecutive years. Global boards list active, verified accounts with
at least the minimum settled picks in the period (15 a month, 50 a season,
10 disagreements for beat_model); following lists the viewer and the active
users they follow, with no minimum and no email rule, and is 401
sign_in_required for a guest. Ranks are shared competition ranks on equal
points; inside a tie, accuracy descending, then the case-folded username,
then the user id. `me` is the viewer's own row; model_row, the ghost row, is
in test_ghost_row.py (PREDICTIONS-010), and null on beat_model.

Paging and the cursor are in test_boards_paging.py, statement counts in
test_statement_counts.py, hidden open picks in test_hidden_open_picks.py.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from app.predictions import boards
from tests.predictions import support

MONTH = "2027-01"
SEASON = "2026-27"
MONTH_GLOBAL = f"board=points&period=month&key={MONTH}&scope=global"
SEASON_GLOBAL = f"board=points&period=season&key={SEASON}&scope=global"
BEAT_GLOBAL = f"board=beat_model&period=season&key={SEASON}&scope=global"
MONTH_FOLLOWING = f"board=points&period=month&key={MONTH}&scope=following"
SEASON_FOLLOWING = f"board=points&period=season&key={SEASON}&scope=following"
BEAT_FOLLOWING = f"board=beat_model&period=season&key={SEASON}&scope=following"

_BOARD_KEYS = {"entries", "me", "minimum", "model_row", "next_before_rank"}
_ENTRY_KEYS = {"rank", "user", "points", "won", "lost", "accuracy"}
_USER_KEYS = {"id", "username", "profile_picture_key", "avatar_inner_color", "avatar_outer_color"}


@pytest.fixture()
def prediction(reads_world) -> int:
    """A model_predictions row the beat-the-model picks point at."""
    return support.add_prediction(
        reads_world.engine,
        model_id=reads_world.model_id,
        nba_game_id=22600801,
        home=reads_world.home,
        away=reads_world.away,
        tipoff_at=datetime(2027, 1, 16, 0, 30, tzinfo=UTC),
        home_win_prob="0.5000",
    )


def _board(api, query: str, *, as_=None):
    response = api.get(f"/predictions/leaderboards?{query}", as_=as_)
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == _BOARD_KEYS
    for entry in body["entries"]:
        assert set(entry) == _ENTRY_KEYS
        assert set(entry["user"]) == _USER_KEYS
    return body


def _names(body) -> list[str]:
    return [e["user"]["username"] for e in body["entries"]]


def _ranked(body) -> list[tuple[str, int]]:
    return [(e["user"]["username"], e["rank"]) for e in body["entries"]]


def _member(world, name: str, *, verified=True, deactivated=False, **record):
    user = support.add_member(world.engine, name, verified=verified, deactivated=deactivated)
    if record:
        support.add_record(world.engine, user_id=user.id, team_id=world.home, **record)
    return user


def _beat(prediction: int, prob: str) -> dict:
    return {"model_prob": prob, "prediction_id": prediction}


# -------------------------------------------------------------- constants


def test_the_board_constants():
    assert boards.MONTH_MINIMUM == 15
    assert boards.SEASON_MINIMUM == 50
    assert boards.BEAT_THE_MODEL_MINIMUM == 10
    assert boards.PAGE_SIZE == 50


@pytest.mark.parametrize(
    ("query", "minimum"),
    [
        (MONTH_GLOBAL, 15),
        (f"period=month&key={MONTH}", 15),
        (SEASON_GLOBAL, 50),
        (f"period=season&key={SEASON}", 50),
        (BEAT_GLOBAL, 10),
    ],
)
def test_minimum_states_the_global_rule(reads_world, reads_api, query, minimum):
    body = _board(reads_api, query)
    assert body["minimum"] == minimum
    assert body["entries"] == []
    assert body["me"] is None
    # PREDICTIONS-010: the featured model with no predictions is a zero ghost
    # row on the points boards; beat_model has none.
    assert body["model_row"] == (
        None
        if minimum == 10
        else {
            "model_key": "elo-v1",
            "name": "elo-v1",
            "points": 0,
            "won": 0,
            "lost": 0,
            "accuracy": None,
        }
    )
    assert body["next_before_rank"] is None


@pytest.mark.parametrize("query", [MONTH_FOLLOWING, SEASON_FOLLOWING, BEAT_FOLLOWING])
def test_following_has_no_minimum(reads_world, reads_api, query):
    viewer = _member(reads_world, "viewer")
    assert _board(reads_api, query, as_=viewer)["minimum"] == 0


# ------------------------------------------------------------- ranks


def test_shared_competition_ranks(reads_world, reads_api):
    _member(reads_world, "dora", won=2, lost=13)
    _member(reads_world, "carol", won=3, lost=12)
    _member(reads_world, "ann", won=4, lost=11)
    _member(reads_world, "bob", won=3, lost=12)
    body = _board(reads_api, MONTH_GLOBAL)
    assert _ranked(body) == [("ann", 1), ("bob", 2), ("carol", 2), ("dora", 4)]
    first = body["entries"][0]
    assert (first["points"], first["won"], first["lost"]) == (40, 4, 11)
    assert first["accuracy"] == 0.2667


def test_points_come_from_the_ledger_not_the_pick_count(reads_world, reads_api):
    _member(reads_world, "many", won=4, lost=11, points=10)
    _member(reads_world, "few", won=3, lost=12, points=20)
    body = _board(reads_api, MONTH_GLOBAL)
    assert [(e["user"]["username"], e["points"]) for e in body["entries"]] == [
        ("few", 60),
        ("many", 40),
    ]


def test_inside_a_tie_accuracy_then_casefolded_username_then_id(reads_world, reads_api):
    # Created in an order that neither the id nor a plain sort explains.
    _member(reads_world, "u_lo_acc", won=2, lost=13, points=15)  # 30 points, 0.1333
    _member(reads_world, "u_hi_acc", won=3, lost=12)  # 30 points, 0.2
    _member(reads_world, "Bob", won=3, lost=12)
    _member(reads_world, "alice", won=3, lost=12)
    # "Straße" and "strasse" differ in lower() but not in casefold(): the id decides.
    _member(reads_world, "Straße", won=3, lost=12)
    _member(reads_world, "strasse", won=3, lost=12)
    _member(reads_world, "top", won=5, lost=10)
    body = _board(reads_api, MONTH_GLOBAL)
    assert _ranked(body) == [
        ("top", 1),
        ("alice", 2),
        ("Bob", 2),
        ("Straße", 2),
        ("strasse", 2),
        ("u_hi_acc", 2),
        ("u_lo_acc", 2),
    ]


def test_a_correction_reversal_lowers_points(reads_world, reads_api):
    viewer = _member(reads_world, "viewer", won=2)
    rival = _member(reads_world, "rival", won=2)
    support.follow(reads_world.engine, viewer.id, rival.id)
    (corrected,) = support.add_picks(
        reads_world.engine, user_id=rival.id, team_id=reads_world.home, status="won", n=1
    )
    before = _board(reads_api, MONTH_FOLLOWING, as_=viewer)
    assert _ranked(before) == [("rival", 1), ("viewer", 2)]
    assert before["entries"][0]["points"] == 30

    support.add_ledger(reads_world.engine, corrected, -10)
    support.set_status(reads_world.engine, corrected, "lost")
    after = _board(reads_api, MONTH_FOLLOWING, as_=viewer)
    assert _ranked(after) == [("viewer", 1), ("rival", 1)]
    rival_row = after["entries"][1]
    assert (rival_row["points"], rival_row["won"], rival_row["lost"]) == (20, 2, 1)
    assert rival_row["accuracy"] == 0.6667


def test_entry_user_is_the_public_profile(reads_world, reads_api):
    user = _member(reads_world, "Pat", won=15)
    (entry,) = _board(reads_api, MONTH_GLOBAL)["entries"]
    assert entry["user"] == {
        "id": user.id,
        "username": "Pat",
        "profile_picture_key": None,
        "avatar_inner_color": None,
        "avatar_outer_color": None,
    }
    assert entry["accuracy"] == 1.0


# --------------------------------------------------------------- minimums


def test_the_month_minimum_exactly_and_one_below(reads_world, reads_api):
    _member(reads_world, "at", won=1, lost=14)
    _member(reads_world, "below", won=13, lost=1, void=3, open_=2)
    assert _names(_board(reads_api, MONTH_GLOBAL)) == ["at"]


def test_the_season_minimum_exactly_and_one_below(reads_world, reads_api):
    _member(reads_world, "at", won=10, lost=40)
    _member(reads_world, "below", won=40, lost=9, void=5)
    assert _names(_board(reads_api, SEASON_GLOBAL)) == ["at"]


def test_the_beat_model_minimum_exactly_and_one_below(reads_world, reads_api, prediction):
    at = _member(reads_world, "at")
    support.add_record(
        reads_world.engine,
        user_id=at.id,
        team_id=reads_world.home,
        won=4,
        lost=6,
        **_beat(prediction, "0.4999"),
    )
    below = _member(reads_world, "below", won=20, lost=20)
    support.add_record(
        reads_world.engine,
        user_id=below.id,
        team_id=reads_world.home,
        won=9,
        **_beat(prediction, "0.1000"),
    )
    support.add_record(
        reads_world.engine,
        user_id=below.id,
        team_id=reads_world.home,
        won=5,
        **_beat(prediction, "0.5000"),
    )
    support.add_record(
        reads_world.engine,
        user_id=below.id,
        team_id=reads_world.home,
        void=3,
        **_beat(prediction, "0.1000"),
    )
    body = _board(reads_api, BEAT_GLOBAL)
    assert _names(body) == ["at"]
    (entry,) = body["entries"]
    assert (entry["won"], entry["lost"], entry["points"]) == (4, 6, -2)


def test_the_season_board_counts_every_month_of_the_season(reads_world, reads_api):
    user = _member(reads_world, "steady")
    for day in (date(2026, 10, 25), date(2026, 12, 1), date(2027, 3, 1), date(2027, 4, 12)):
        support.add_record(
            reads_world.engine,
            user_id=user.id,
            team_id=reads_world.home,
            won=5,
            lost=8,
            game_date=day,
        )
    support.add_record(
        reads_world.engine,
        user_id=user.id,
        team_id=reads_world.home,
        won=30,
        season="2025-26",
        game_date=date(2026, 3, 1),
    )
    (entry,) = _board(reads_api, SEASON_GLOBAL)["entries"]
    assert (entry["won"], entry["lost"], entry["points"]) == (20, 32, 200)


# ------------------------------------------------------ who is on a board


def test_an_unverified_user_is_left_out_of_global_boards_without_a_gap(reads_world, reads_api):
    _member(reads_world, "first", won=6, lost=44)
    _member(reads_world, "hidden", verified=False, won=5, lost=45)
    _member(reads_world, "third", won=4, lost=46)
    for query in (MONTH_GLOBAL, SEASON_GLOBAL):
        assert _ranked(_board(reads_api, query)) == [("first", 1), ("third", 2)]


def test_an_unverified_user_is_left_out_of_the_beat_model_board(reads_world, reads_api, prediction):
    for name, verified in (("shown", True), ("hidden", False)):
        user = _member(reads_world, name, verified=verified)
        support.add_record(
            reads_world.engine,
            user_id=user.id,
            team_id=reads_world.home,
            won=10,
            **_beat(prediction, "0.3000"),
        )
    assert _ranked(_board(reads_api, BEAT_GLOBAL)) == [("shown", 1)]


def test_an_unverified_user_is_on_the_following_board(reads_world, reads_api):
    viewer = _member(reads_world, "viewer", verified=False, won=1)
    friend = _member(reads_world, "friend", verified=False, won=2, lost=1)
    support.follow(reads_world.engine, viewer.id, friend.id)
    body = _board(reads_api, MONTH_FOLLOWING, as_=viewer)
    assert _ranked(body) == [("friend", 1), ("viewer", 2)]


def test_a_deactivated_user_is_left_out_everywhere(reads_world, reads_api, prediction):
    viewer = _member(reads_world, "viewer", won=8, lost=42)
    gone = _member(reads_world, "gone", deactivated=True, won=20, lost=30)
    support.add_record(
        reads_world.engine,
        user_id=gone.id,
        team_id=reads_world.home,
        won=10,
        **_beat(prediction, "0.2000"),
    )
    support.add_record(
        reads_world.engine,
        user_id=viewer.id,
        team_id=reads_world.home,
        won=10,
        **_beat(prediction, "0.2000"),
    )
    support.follow(reads_world.engine, viewer.id, gone.id)
    for query in (
        MONTH_GLOBAL,
        SEASON_GLOBAL,
        BEAT_GLOBAL,
        MONTH_FOLLOWING,
        SEASON_FOLLOWING,
        BEAT_FOLLOWING,
    ):
        assert _ranked(_board(reads_api, query, as_=viewer)) == [("viewer", 1)], query


def test_following_lists_the_viewer_and_whom_they_follow_only(reads_world, reads_api):
    viewer = _member(reads_world, "viewer", won=1, lost=1)
    followed = _member(reads_world, "followed", won=1)
    _member(reads_world, "stranger", won=15)
    fan = _member(reads_world, "fan", won=3)
    support.follow(reads_world.engine, viewer.id, followed.id)
    support.follow(reads_world.engine, fan.id, viewer.id)
    body = _board(reads_api, MONTH_FOLLOWING, as_=viewer)
    assert _ranked(body) == [("followed", 1), ("viewer", 1)]


def test_following_as_a_guest_is_sign_in_required(reads_world, reads_api):
    for query in (MONTH_FOLLOWING, SEASON_FOLLOWING, BEAT_FOLLOWING):
        response = reads_api.get(f"/predictions/leaderboards?{query}", as_=None)
        assert response.status_code == 401
        assert response.json() == {"detail": "sign_in_required"}


# ------------------------------------------------------------- the period


def test_a_january_board_counts_only_january(reads_world, reads_api):
    viewer = _member(reads_world, "viewer")
    for day, record in (
        (date(2026, 12, 31), {"won": 1}),
        (date(2027, 1, 1), {"won": 2}),
        (date(2027, 1, 31), {"lost": 1}),
        (date(2027, 2, 1), {"won": 4}),
    ):
        support.add_record(
            reads_world.engine, user_id=viewer.id, team_id=reads_world.home, game_date=day, **record
        )
    (month,) = _board(reads_api, MONTH_FOLLOWING, as_=viewer)["entries"]
    assert (month["won"], month["lost"], month["points"]) == (2, 1, 20)
    (season,) = _board(reads_api, SEASON_FOLLOWING, as_=viewer)["entries"]
    assert (season["won"], season["lost"], season["points"]) == (7, 1, 70)


def test_a_november_board_belongs_to_the_season_that_starts_that_autumn(reads_world, reads_api):
    viewer = _member(reads_world, "viewer")
    for day, record in (
        (date(2026, 10, 31), {"won": 1}),
        (date(2026, 11, 1), {"won": 1}),
        (date(2026, 11, 30), {"lost": 2}),
        (date(2026, 12, 1), {"won": 3}),
    ):
        support.add_record(
            reads_world.engine, user_id=viewer.id, team_id=reads_world.home, game_date=day, **record
        )
    query = "board=points&period=month&key=2026-11&scope=following"
    (month,) = _board(reads_api, query, as_=viewer)["entries"]
    assert (month["won"], month["lost"], month["points"]) == (1, 2, 10)


def test_the_month_minimum_counts_only_that_month(reads_world, reads_api):
    _member(reads_world, "inside", won=3, lost=12)
    late = _member(reads_world, "late", won=2, lost=12)
    support.add_record(
        reads_world.engine,
        user_id=late.id,
        team_id=reads_world.home,
        won=10,
        game_date=date(2027, 2, 3),
    )
    assert _names(_board(reads_api, MONTH_GLOBAL)) == ["inside"]


def test_another_season_is_its_own_board(reads_world, reads_api):
    _member(reads_world, "now", won=50)
    old = _member(reads_world, "then")
    support.add_record(
        reads_world.engine,
        user_id=old.id,
        team_id=reads_world.home,
        won=50,
        season="2025-26",
        game_date=date(2026, 1, 20),
    )
    assert _names(_board(reads_api, SEASON_GLOBAL)) == ["now"]
    assert _names(_board(reads_api, "period=season&key=2025-26")) == ["then"]
    # January 2026 belongs to 2025-26.
    assert _names(_board(reads_api, "period=month&key=2026-01")) == ["then"]


def test_beat_model_is_season_only(reads_world, reads_api):
    viewer = _member(reads_world, "viewer")
    for scope in ("global", "following"):
        response = reads_api.get(
            f"/predictions/leaderboards?board=beat_model&period=month&key={MONTH}&scope={scope}",
            as_=viewer,
        )
        assert response.status_code == 422
        assert response.json() == {"detail": "beat_model_is_season_only"}


@pytest.mark.parametrize(
    "query",
    [
        "period=month&key=2027-1",
        "period=month&key=2027-13",
        "period=month&key=2027-00",
        "period=month&key=27-01",
        "period=month&key=2027-01-01",
        "period=month&key=2026-27",
        "period=month&key=",
        "period=season&key=2026-28",
        "period=season&key=2026-26",
        "period=season&key=2026-2027",
        "period=season&key=2026",
        "period=season&key=2027-01",
        "period=season&key=26-27",
    ],
)
def test_a_malformed_key_is_422(reads_world, reads_api, query):
    assert reads_api.get(f"/predictions/leaderboards?{query}").status_code == 422


# ------------------------------------------------------------ beat the model


def test_beat_model_counts_only_picks_below_one_half(reads_world, reads_api, prediction):
    viewer = _member(reads_world, "viewer")
    engine, team = reads_world.engine, reads_world.home
    for record, prob in (
        ({"won": 2}, "0.4000"),
        ({"lost": 1}, "0.3000"),
        ({"won": 3}, "0.5000"),
        ({"lost": 2}, "0.6000"),
        ({"void": 2}, "0.1000"),
    ):
        support.add_record(
            engine, user_id=viewer.id, team_id=team, **record, **_beat(prediction, prob)
        )
    support.add_record(engine, user_id=viewer.id, team_id=team, won=4)
    (entry,) = _board(reads_api, BEAT_FOLLOWING, as_=viewer)["entries"]
    assert (entry["won"], entry["lost"], entry["points"]) == (2, 1, 1)
    assert entry["accuracy"] == 0.6667


def test_beat_model_ranks_by_won_minus_lost(reads_world, reads_api, prediction):
    for name, won, lost in (("q", 6, 4), ("r", 10, 5), ("p", 8, 2)):
        user = _member(reads_world, name)
        support.add_record(
            reads_world.engine,
            user_id=user.id,
            team_id=reads_world.home,
            won=won,
            lost=lost,
            points=20,
            **_beat(prediction, "0.2500"),
        )
    body = _board(reads_api, BEAT_GLOBAL)
    assert [(e["user"]["username"], e["rank"], e["points"]) for e in body["entries"]] == [
        ("p", 1, 6),
        ("r", 2, 5),
        ("q", 3, 2),
    ]


# --------------------------------------------------------------------- me


def _me(api, query, viewer):
    return _board(api, query, as_=viewer)["me"]


def test_me_is_null_for_a_guest(reads_world, reads_api):
    _member(reads_world, "listed", won=15)
    body = _board(reads_api, MONTH_GLOBAL, as_=None)
    assert body["me"] is None
    assert _names(body) == ["listed"]


def test_me_below_the_minimum(reads_world, reads_api):
    viewer = _member(reads_world, "viewer", won=5, lost=3, void=2, open_=4)
    me = _me(reads_api, MONTH_GLOBAL, viewer)
    assert me == {
        "rank": None,
        "user": {
            "id": viewer.id,
            "username": "viewer",
            "profile_picture_key": None,
            "avatar_inner_color": None,
            "avatar_outer_color": None,
        },
        "points": 50,
        "won": 5,
        "lost": 3,
        "accuracy": 0.625,
        "picks_to_qualify": 7,
        "needs_verified_email": False,
    }
    assert _me(reads_api, SEASON_GLOBAL, viewer)["picks_to_qualify"] == 42


def test_me_with_no_picks(reads_world, reads_api):
    viewer = _member(reads_world, "viewer")
    for query, to_qualify in ((MONTH_GLOBAL, 15), (SEASON_GLOBAL, 50), (BEAT_GLOBAL, 10)):
        me = _me(reads_api, query, viewer)
        assert me["rank"] is None
        assert (me["points"], me["won"], me["lost"], me["accuracy"]) == (0, 0, 0, None)
        assert me["picks_to_qualify"] == to_qualify
        assert me["needs_verified_email"] is False


def test_me_when_listed_is_my_entry(reads_world, reads_api):
    _member(reads_world, "leader", won=10, lost=5)
    viewer = _member(reads_world, "viewer", won=6, lost=11)
    body = _board(reads_api, MONTH_GLOBAL, as_=viewer)
    entry = body["entries"][1]
    assert entry["user"]["id"] == viewer.id
    me = body["me"]
    assert me["rank"] == entry["rank"] == 2
    assert {k: me[k] for k in _ENTRY_KEYS} == entry
    assert me["picks_to_qualify"] == 0
    assert me["needs_verified_email"] is False


def test_me_unverified_on_a_global_board(reads_world, reads_api):
    viewer = _member(reads_world, "viewer", verified=False, won=10, lost=10)
    body = _board(reads_api, MONTH_GLOBAL, as_=viewer)
    assert body["entries"] == []
    me = body["me"]
    assert me["rank"] is None
    assert (me["points"], me["won"], me["lost"]) == (100, 10, 10)
    assert me["picks_to_qualify"] == 0
    assert me["needs_verified_email"] is True
    assert _me(reads_api, SEASON_GLOBAL, viewer)["picks_to_qualify"] == 30


def test_me_unverified_on_the_following_board(reads_world, reads_api):
    viewer = _member(reads_world, "viewer", verified=False, won=1, lost=2)
    me = _me(reads_api, MONTH_FOLLOWING, viewer)
    assert me["rank"] == 1
    assert (me["points"], me["won"], me["lost"]) == (10, 1, 2)
    assert me["picks_to_qualify"] == 0
    assert me["needs_verified_email"] is False


def test_me_on_beat_model_counts_disagreements(reads_world, reads_api, prediction):
    viewer = _member(reads_world, "viewer", won=20, lost=20)
    support.add_record(
        reads_world.engine,
        user_id=viewer.id,
        team_id=reads_world.home,
        won=3,
        lost=1,
        **_beat(prediction, "0.3000"),
    )
    me = _me(reads_api, BEAT_GLOBAL, viewer)
    assert me["rank"] is None
    assert (me["won"], me["lost"], me["points"]) == (3, 1, 2)
    assert me["picks_to_qualify"] == 6


def test_model_row_is_null_on_beat_the_model(reads_world, reads_api):
    # The points boards' ghost row is pinned in test_ghost_row.py (PREDICTIONS-010).
    viewer = _member(reads_world, "viewer", won=50)
    for query in (BEAT_GLOBAL, BEAT_FOLLOWING):
        assert _board(reads_api, query, as_=viewer)["model_row"] is None

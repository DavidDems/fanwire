"""PREDICTIONS-005: GET /predictions/leaderboards, the boards' rules.

board=points ranks by the ledger's sum in the period; board=beat_model by
the user's wins minus our prediction's wins over the same settled picks,
every one made while we had a prediction (model_prob set), whichever side
the model was on, season only. period=month takes YYYY-MM and counts picks
whose game_date is in that month; period=season takes YYYY-YY with
consecutive years. A global board lists every active account with at least
one settled pick in the period, verified email or not; following lists the
viewer and the active users they follow the same way, and is 401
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
from sqlalchemy import text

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

_BOARD_KEYS = {"entries", "me", "model_row", "next_before_rank"}
_ENTRY_KEYS = {
    "rank",
    "user",
    "points",
    "won",
    "lost",
    "accuracy",
    "model_won",
    "model_lost",
}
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


# ---------------------------------------------------------- an empty board


def test_a_page_is_50():
    assert boards.PAGE_SIZE == 50


@pytest.mark.parametrize(
    ("query", "has_ghost"),
    [
        (MONTH_GLOBAL, True),
        (f"period=month&key={MONTH}", True),
        (SEASON_GLOBAL, True),
        (f"period=season&key={SEASON}", True),
        (BEAT_GLOBAL, False),
    ],
)
def test_an_empty_global_board(reads_world, reads_api, query, has_ghost):
    body = _board(reads_api, query)
    assert body["entries"] == []
    assert body["me"] is None
    # PREDICTIONS-010: the featured model with no predictions is a zero ghost
    # row on the points boards; beat_model has none.
    zero = {
        "model_key": "elo-v1",
        "name": "elo-v1",
        "points": 0,
        "won": 0,
        "lost": 0,
        "accuracy": None,
    }
    assert body["model_row"] == (zero if has_ghost else None)
    assert body["next_before_rank"] is None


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


# -------------------------------------------------- one settled pick is enough


@pytest.mark.parametrize("query", [MONTH_GLOBAL, SEASON_GLOBAL])
def test_one_settled_pick_lists_a_user(reads_world, reads_api, query):
    _member(reads_world, "one_won", won=1)
    _member(reads_world, "one_lost", lost=1)
    _member(reads_world, "nothing_settled", void=3, open_=2)
    _member(reads_world, "no_picks")
    assert _ranked(_board(reads_api, query)) == [("one_won", 1), ("one_lost", 2)]


def test_one_compared_pick_lists_a_user_on_beat_the_model(reads_world, reads_api, prediction):
    _member(reads_world, "agreed", won=1, **_beat(prediction, "0.7000"))
    _member(reads_world, "disagreed", lost=1, **_beat(prediction, "0.3000"))
    _member(reads_world, "nothing_settled", void=3, open_=2, **_beat(prediction, "0.3000"))
    # Picked while we had no prediction: nothing to compare.
    _member(reads_world, "not_compared", won=4)
    assert _ranked(_board(reads_api, BEAT_GLOBAL)) == [("agreed", 1), ("disagreed", 2)]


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


def test_an_unverified_user_is_ranked_like_anyone_else(reads_world, reads_api, prediction):
    beat = _beat(prediction, "0.3000")
    _member(reads_world, "first", won=6, lost=4, **beat)
    _member(reads_world, "unverified", verified=False, won=5, lost=5, **beat)
    _member(reads_world, "third", won=4, lost=6, **beat)
    for query in (MONTH_GLOBAL, SEASON_GLOBAL, BEAT_GLOBAL):
        assert _ranked(_board(reads_api, query)) == [
            ("first", 1),
            ("unverified", 2),
            ("third", 3),
        ], query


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


def test_a_month_lists_only_users_with_a_pick_settled_in_it(reads_world, reads_api):
    _member(reads_world, "inside", won=1)
    _member(reads_world, "later", won=10, game_date=date(2027, 2, 3))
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


def test_beat_model_compares_every_settled_pick_with_the_model(reads_world, reads_api, prediction):
    viewer = _member(reads_world, "viewer")
    engine, team = reads_world.engine, reads_world.home
    for record, prob in (
        # Against the model: it won when the user lost.
        ({"won": 2}, "0.4000"),
        ({"lost": 1}, "0.4999"),
        # With the model: they won and lost together.
        ({"won": 3}, "0.5001"),
        ({"lost": 2}, "0.6000"),
        # Not settled: never counted.
        ({"void": 2, "open_": 2}, "0.1000"),
    ):
        support.add_record(
            engine, user_id=viewer.id, team_id=team, **record, **_beat(prediction, prob)
        )
    # Picked while we had no prediction: nothing to compare.
    support.add_record(engine, user_id=viewer.id, team_id=team, won=4)
    (entry,) = _board(reads_api, BEAT_FOLLOWING, as_=viewer)["entries"]
    assert (entry["won"], entry["lost"], entry["accuracy"]) == (5, 3, 0.625)
    assert (entry["model_won"], entry["model_lost"]) == (4, 4)
    assert entry["points"] == 1


@pytest.mark.parametrize(
    ("side", "model"),
    [("home", (2, 1)), ("away", (1, 2))],
)
def test_at_exactly_one_half_the_model_is_on_the_home_side(
    reads_world, reads_api, prediction, side, model
):
    # The ghost row's rule (boards._model_row): home when home_win_prob >= 0.5.
    viewer = _member(reads_world, "viewer", won=2, lost=1, **_beat(prediction, "0.5000"))
    with reads_world.engine.begin() as conn:
        conn.execute(text("UPDATE picks SET picked_side = :side"), {"side": side})
    (entry,) = _board(reads_api, BEAT_FOLLOWING, as_=viewer)["entries"]
    assert (entry["won"], entry["lost"]) == (2, 1)
    assert (entry["model_won"], entry["model_lost"]) == model
    assert entry["points"] == 2 - model[0]


def test_beat_model_ranks_by_wins_over_the_models(reads_world, reads_api, prediction):
    # (won, lost) with the model, then against it. "followers" wins the most
    # and beats the model at nothing; accuracy orders the two at +2.
    for name, agreed, against in (
        ("followers", (20, 5), (0, 0)),
        ("bold", (0, 0), (5, 1)),
        ("mixed_hi", (10, 0), (3, 1)),
        ("mixed_lo", (0, 10), (3, 1)),
        ("behind", (9, 1), (1, 3)),
    ):
        user = _member(reads_world, name)
        for (won, lost), prob in ((agreed, "0.7500"), (against, "0.2500")):
            support.add_record(
                reads_world.engine,
                user_id=user.id,
                team_id=reads_world.home,
                won=won,
                lost=lost,
                points=20,
                **_beat(prediction, prob),
            )
    body = _board(reads_api, BEAT_GLOBAL)
    assert [(e["user"]["username"], e["rank"], e["points"]) for e in body["entries"]] == [
        ("bold", 1, 4),
        ("mixed_hi", 2, 2),
        ("mixed_lo", 2, 2),
        ("followers", 4, 0),
        ("behind", 5, -2),
    ]


def test_the_models_record_is_null_on_the_points_boards(reads_world, reads_api, prediction):
    viewer = _member(reads_world, "viewer", won=2, lost=1, **_beat(prediction, "0.3000"))
    for query in (MONTH_GLOBAL, SEASON_GLOBAL, MONTH_FOLLOWING, SEASON_FOLLOWING):
        body = _board(reads_api, query, as_=viewer)
        for row in (*body["entries"], body["me"]):
            assert (row["model_won"], row["model_lost"]) == (None, None), query


# --------------------------------------------------------------------- me


def _me(api, query, viewer):
    return _board(api, query, as_=viewer)["me"]


def test_me_is_null_for_a_guest(reads_world, reads_api):
    _member(reads_world, "listed", won=15)
    body = _board(reads_api, MONTH_GLOBAL, as_=None)
    assert body["me"] is None
    assert _names(body) == ["listed"]


@pytest.mark.parametrize("verified", [True, False])
def test_me_is_my_whole_row(reads_world, reads_api, verified):
    viewer = _member(reads_world, "viewer", verified=verified, won=5, lost=3, void=2, open_=4)
    for query in (MONTH_GLOBAL, SEASON_GLOBAL, MONTH_FOLLOWING):
        assert _me(reads_api, query, viewer) == {
            "rank": 1,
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
            "model_won": None,
            "model_lost": None,
        }, query


@pytest.mark.parametrize(
    ("query", "model"),
    [(MONTH_GLOBAL, None), (SEASON_GLOBAL, None), (MONTH_FOLLOWING, None), (BEAT_GLOBAL, 0)],
)
def test_me_with_no_settled_picks_is_unranked(reads_world, reads_api, query, model):
    viewer = _member(reads_world, "viewer", void=1, open_=2)
    body = _board(reads_api, query, as_=viewer)
    assert body["entries"] == []
    me = body["me"]
    assert me["rank"] is None
    assert (me["points"], me["won"], me["lost"], me["accuracy"]) == (0, 0, 0, None)
    assert (me["model_won"], me["model_lost"]) == (model, model)


def test_me_is_my_entry(reads_world, reads_api, prediction):
    _member(reads_world, "leader", won=10, lost=5, **_beat(prediction, "0.3000"))
    viewer = _member(reads_world, "viewer", won=6, lost=11, **_beat(prediction, "0.3000"))
    for query in (MONTH_GLOBAL, BEAT_GLOBAL):
        body = _board(reads_api, query, as_=viewer)
        entry = body["entries"][1]
        assert entry["user"]["id"] == viewer.id
        assert entry["rank"] == 2
        assert body["me"] == entry


def test_me_past_the_first_page_keeps_my_rank(reads_world, reads_api):
    viewer = _member(reads_world, "zz_last", lost=1)
    for n in range(boards.PAGE_SIZE):
        _member(reads_world, f"ahead{n:02d}", won=1)
    body = _board(reads_api, MONTH_GLOBAL, as_=viewer)
    assert "zz_last" not in _names(body)
    assert body["me"]["rank"] == boards.PAGE_SIZE + 1


def test_model_row_is_null_on_beat_the_model(reads_world, reads_api):
    # The points boards' ghost row is pinned in test_ghost_row.py (PREDICTIONS-010).
    viewer = _member(reads_world, "viewer", won=50)
    for query in (BEAT_GLOBAL, BEAT_FOLLOWING):
        assert _board(reads_api, query, as_=viewer)["model_row"] is None

"""PREDICTIONS-005: open picks are hidden until the lock (ADR 0040 item 4).

Another user's open pick is absent from my_pick, from community before the
lock, from the record and from every board; after the lock it counts in
community; its owner sees it in my_pick and /me/picks.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from tests.predictions import support

GAME = 22601001
STARTS = datetime(2027, 1, 15, 19, 30)
LOCK = datetime(2027, 1, 16, 0, 30, tzinfo=UTC)
EARLY = LOCK - timedelta(days=1)

BOARDS = (
    "board=points&period=month&key=2027-01&scope=global",
    "board=points&period=season&key=2026-27&scope=global",
    "board=beat_model&period=season&key=2026-27&scope=global",
    "board=points&period=month&key=2027-01&scope=following",
    "board=points&period=season&key=2026-27&scope=following",
    "board=beat_model&period=season&key=2026-27&scope=following",
)


@pytest.fixture()
def game(reads_world):
    """GAME scheduled, with the owner's open home pick on it."""
    support.add_scheduled(
        reads_world.engine, GAME, STARTS, home=reads_world.home, away=reads_world.away
    )
    owner = support.add_member(reads_world.engine, "owner")
    viewer = support.add_member(reads_world.engine, "viewer")
    pick_id = support.add_pick(
        reads_world.engine,
        user_id=owner.id,
        nba_game_id=GAME,
        team_id=reads_world.home,
        side="home",
        updated_at=EARLY - timedelta(days=1),
    )
    return owner, viewer, pick_id


def _game(api, **kwargs):
    response = api.get(f"/predictions/games/{GAME}", **kwargs)
    assert response.status_code == 200, response.text
    return response.json()


def _listed(api, **kwargs):
    response = api.get("/predictions/games?season=2026-27", **kwargs)
    assert response.status_code == 200, response.text
    (only,) = response.json()["games"]
    return only


def test_another_users_open_pick_is_not_my_pick(reads_world, reads_api, game):
    _, viewer, _ = game
    for at in (EARLY, LOCK):
        assert _game(reads_api, at=at, as_=viewer)["my_pick"] is None
        assert _listed(reads_api, at=at, as_=viewer)["my_pick"] is None


def test_an_open_pick_is_out_of_community_before_the_lock(reads_world, reads_api, game):
    owner, viewer, _ = game
    for caller in (None, viewer, owner):
        assert _game(reads_api, at=LOCK - timedelta(seconds=1), as_=caller)["community"] is None
        assert _listed(reads_api, as_=caller)["community"] is None


def test_an_open_pick_counts_in_community_after_the_lock(reads_world, reads_api, game):
    _, viewer, _ = game
    split = {"home_share": 1.0, "away_share": 0.0, "picks": 1}
    assert _game(reads_api, at=LOCK, as_=viewer)["community"] == split
    assert _listed(reads_api, as_=None)["community"] == split


def test_the_owner_sees_it_in_my_pick_and_me_picks(reads_world, reads_api, game):
    owner, viewer, pick_id = game
    assert _game(reads_api, at=EARLY, as_=owner)["my_pick"]["id"] == pick_id
    assert _listed(reads_api, as_=owner)["my_pick"]["id"] == pick_id
    mine = reads_api.get("/predictions/me/picks", as_=owner).json()["picks"]
    assert [p["id"] for p in mine] == [pick_id]
    assert mine[0]["status"] == "open"
    assert reads_api.get("/predictions/me/picks", as_=viewer).json()["picks"] == []


def test_an_open_pick_is_never_in_the_record(reads_world, reads_api, game):
    owner, viewer, _ = game
    support.add_record(
        reads_world.engine, user_id=owner.id, team_id=reads_world.home, won=1, lost=1, open_=6
    )
    for caller in (None, viewer, owner):
        for at in (EARLY, LOCK):
            response = reads_api.get(f"/predictions/users/{owner.id}/record", as_=caller, at=at)
            assert response.status_code == 200
            record = response.json()
            assert (record["won"], record["lost"], record["voided"]) == (1, 1, 0)
            assert record["accuracy"] == 0.5


def test_an_open_pick_is_on_no_board(reads_world, reads_api, game):
    owner, viewer, _ = game
    prediction = support.add_prediction(
        reads_world.engine,
        model_id=reads_world.model_id,
        nba_game_id=GAME,
        home=reads_world.home,
        away=reads_world.away,
        tipoff_at=LOCK,
        home_win_prob="0.5000",
    )
    engine, team = reads_world.engine, reads_world.home
    february = {"season": "2026-27", "game_date": date(2027, 2, 10)}
    beat = {"model_prob": "0.3000", "prediction_id": prediction, **february}
    # Open picks on top of the settled ones: 14 in January, 49 in the
    # season, 9 of them compared with the model.
    support.add_record(engine, user_id=owner.id, team_id=team, won=5, lost=9, open_=30)
    support.add_record(engine, user_id=owner.id, team_id=team, won=20, lost=6, **february)
    support.add_record(engine, user_id=owner.id, team_id=team, won=9, open_=5, **beat)
    support.follow(engine, viewer.id, owner.id)
    settled = {"month": 14, "season": 49, "beat_model": 9}
    for query in BOARDS:
        kind = "beat_model" if "beat_model" in query else query.split("period=")[1].split("&")[0]
        for caller in (None, viewer) if "global" in query else (viewer,):
            for at in (EARLY, LOCK):
                response = reads_api.get(f"/predictions/leaderboards?{query}", as_=caller, at=at)
                assert response.status_code == 200, response.text
                entries = response.json()["entries"]
                owner_rows = [e for e in entries if e["user"]["id"] == owner.id]
                (row,) = owner_rows
                assert row["won"] + row["lost"] == settled[kind], query


def test_open_picks_alone_put_nobody_on_a_board(reads_world, reads_api, game):
    owner, _, _ = game
    support.add_record(reads_world.engine, user_id=owner.id, team_id=reads_world.home, open_=9)
    for query in BOARDS:
        body = reads_api.get(f"/predictions/leaderboards?{query}", as_=owner).json()
        assert body["entries"] == [], query
        assert body["me"]["rank"] is None, query


def test_an_open_pick_is_not_in_my_own_board_row(reads_world, reads_api, game):
    owner, _, _ = game
    support.add_record(
        reads_world.engine, user_id=owner.id, team_id=reads_world.home, won=2, lost=1, open_=9
    )
    me = reads_api.get(
        "/predictions/leaderboards?board=points&period=month&key=2027-01", as_=owner
    ).json()["me"]
    assert (me["won"], me["lost"], me["points"]) == (2, 1, 20)

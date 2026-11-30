"""PREDICTIONS-005: GET /predictions/me/picks.

The caller's picks of any status, newest id first, 25 a page. `season`
filters; state=open is status open, state=settled is won, lost or void;
before_id returns ids below it; next_before_id is the last item's id when
more remain, else null. Each MyPickOut carries lock_at and the picked_team
and opponent refs from one game_outcomes call for the page; a pick whose
game is no longer in game_outcomes has both refs null.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from tests.predictions import support

GAME = 22600601
STARTS = datetime(2027, 1, 15, 19, 30)
LOCK = datetime(2027, 1, 16, 0, 30, tzinfo=UTC)
EARLY = LOCK - timedelta(days=1)

_MY_PICK_KEYS = {
    "id",
    "nba_game_id",
    "season",
    "game_date",
    "lock_at",
    "side",
    "picked_team",
    "opponent",
    "points_if_correct",
    "model_prob",
    "status",
    "settled_at",
}


@pytest.fixture()
def me(reads_world):
    return support.add_member(reads_world.engine, "picker")


def _page(api, caller, query: str = ""):
    response = api.get(f"/predictions/me/picks{'?' + query if query else ''}", as_=caller)
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == {"picks", "next_before_id"}
    for pick in body["picks"]:
        assert set(pick) == _MY_PICK_KEYS
    return body


def _ids(body) -> list[int]:
    return [p["id"] for p in body["picks"]]


def _bulk(world, user, n: int, **kwargs) -> list[int]:
    kwargs.setdefault("status", "open")
    return support.add_picks(world.engine, user_id=user.id, team_id=world.home, n=n, **kwargs)


# ------------------------------------------------------------------ paging


def test_newest_id_first_25_a_page(reads_world, reads_api, me):
    ids = _bulk(reads_world, me, 30)
    newest_first = sorted(ids, reverse=True)

    first = _page(reads_api, me)
    assert _ids(first) == newest_first[:25]
    assert first["next_before_id"] == newest_first[24]

    second = _page(reads_api, me, f"before_id={first['next_before_id']}")
    assert _ids(second) == newest_first[25:]
    assert second["next_before_id"] is None


def test_exactly_one_full_page_has_no_next(reads_world, reads_api, me):
    ids = _bulk(reads_world, me, 25)
    body = _page(reads_api, me)
    assert _ids(body) == sorted(ids, reverse=True)
    assert body["next_before_id"] is None


def test_before_id_returns_only_lower_ids(reads_world, reads_api, me):
    ids = sorted(_bulk(reads_world, me, 5))
    body = _page(reads_api, me, f"before_id={ids[3]}")
    assert _ids(body) == [ids[2], ids[1], ids[0]]
    assert body["next_before_id"] is None


def test_no_picks_is_an_empty_last_page(reads_world, reads_api, me):
    assert _page(reads_api, me) == {"picks": [], "next_before_id": None}


def test_only_the_callers_picks(reads_world, reads_api, me):
    other = support.add_member(reads_world.engine, "other")
    _bulk(reads_world, other, 3)
    _bulk(reads_world, other, 2, status="won")
    mine = _bulk(reads_world, me, 2)
    assert _ids(_page(reads_api, me)) == sorted(mine, reverse=True)


def test_a_guest_is_401(reads_world, reads_api):
    assert reads_api.get("/predictions/me/picks", as_=None).status_code == 401


# ----------------------------------------------------------------- filters


def test_every_status_without_a_state(reads_world, reads_api, me):
    ids = []
    for status in ("open", "won", "lost", "void"):
        ids += _bulk(reads_world, me, 2, status=status)
    body = _page(reads_api, me)
    assert _ids(body) == sorted(ids, reverse=True)


def test_state_open_and_settled(reads_world, reads_api, me):
    by_status = {
        status: _bulk(reads_world, me, 2, status=status)
        for status in ("open", "won", "lost", "void")
    }
    open_page = _page(reads_api, me, "state=open")
    assert _ids(open_page) == sorted(by_status["open"], reverse=True)
    assert {p["status"] for p in open_page["picks"]} == {"open"}

    settled = by_status["won"] + by_status["lost"] + by_status["void"]
    settled_page = _page(reads_api, me, "state=settled")
    assert _ids(settled_page) == sorted(settled, reverse=True)
    assert {p["status"] for p in settled_page["picks"]} == {"won", "lost", "void"}


def test_season_filters(reads_world, reads_api, me):
    old = _bulk(reads_world, me, 2, status="won", season="2025-26", game_date=date(2026, 1, 10))
    new = _bulk(reads_world, me, 3)
    assert _ids(_page(reads_api, me, "season=2025-26")) == sorted(old, reverse=True)
    assert _ids(_page(reads_api, me, "season=2026-27")) == sorted(new, reverse=True)
    assert _ids(_page(reads_api, me, "season=2024-25")) == []


def test_filters_combine_with_paging(reads_world, reads_api, me):
    settled = _bulk(reads_world, me, 27, status="lost")
    _bulk(reads_world, me, 4)
    first = _page(reads_api, me, "state=settled")
    assert _ids(first) == sorted(settled, reverse=True)[:25]
    second = _page(reads_api, me, f"state=settled&before_id={first['next_before_id']}")
    assert _ids(second) == sorted(settled, reverse=True)[25:]
    assert second["next_before_id"] is None


# ---------------------------------------------------------------- the refs


def _pick_on(world, user, game: int, side: str, status: str = "open") -> int:
    return support.add_pick(
        world.engine,
        user_id=user.id,
        nba_game_id=game,
        team_id=world.home if side == "home" else world.away,
        side=side,
        status=status,
        updated_at=EARLY - timedelta(days=1),
    )


def test_refs_and_lock_at_come_from_the_game(reads_world, reads_api, me):
    support.add_scheduled(
        reads_world.engine, GAME, STARTS, home=reads_world.home, away=reads_world.away
    )
    support.add_scheduled(
        reads_world.engine, GAME + 1, STARTS, home=reads_world.home, away=reads_world.away
    )
    home_pick = _pick_on(reads_world, me, GAME, "home")
    away_pick = _pick_on(reads_world, me, GAME + 1, "away")
    by_id = {p["id"]: p for p in _page(reads_api, me)["picks"]}
    celtics = {"id": reads_world.home, "name": "Celtics", "abbreviation": "BOS"}
    knicks = {"id": reads_world.away, "name": "Knicks", "abbreviation": "NYK"}

    assert by_id[home_pick]["picked_team"] == celtics
    assert by_id[home_pick]["opponent"] == knicks
    assert by_id[away_pick]["picked_team"] == knicks
    assert by_id[away_pick]["opponent"] == celtics
    for pick in by_id.values():
        assert datetime.fromisoformat(pick["lock_at"]) == LOCK
        assert pick["side"] in ("home", "away")
        assert pick["points_if_correct"] == 10
        assert pick["model_prob"] is None


def test_a_final_game_gives_refs_too(reads_world, reads_api, me):
    support.add_final(
        reads_world.engine, GAME, STARTS, home=reads_world.home, away=reads_world.away
    )
    pick = _pick_on(reads_world, me, GAME, "away", status="lost")
    (item,) = _page(reads_api, me)["picks"]
    assert item["id"] == pick
    assert item["picked_team"]["id"] == reads_world.away
    assert item["opponent"]["id"] == reads_world.home
    assert datetime.fromisoformat(item["lock_at"]) == LOCK


def test_a_game_no_longer_in_game_outcomes_has_null_refs(reads_world, reads_api, me):
    support.add_scheduled(
        reads_world.engine, GAME, STARTS, home=reads_world.home, away=reads_world.away
    )
    kept = _pick_on(reads_world, me, GAME, "home")
    gone = _pick_on(reads_world, me, GAME + 7, "home", status="void")
    by_id = {p["id"]: p for p in _page(reads_api, me)["picks"]}
    assert by_id[gone]["picked_team"] is None
    assert by_id[gone]["opponent"] is None
    assert by_id[gone]["nba_game_id"] == GAME + 7
    assert by_id[gone]["status"] == "void"
    assert by_id[kept]["picked_team"]["id"] == reads_world.home


def test_the_statement_count_does_not_grow_with_the_page(reads_world, reads_api, me):
    support.add_scheduled(
        reads_world.engine, GAME, STARTS, home=reads_world.home, away=reads_world.away
    )
    _pick_on(reads_world, me, GAME, "home")
    small, small_count = reads_api.count("/predictions/me/picks", as_=me)
    assert len(small.json()["picks"]) == 1

    for n in range(1, 25):
        game = GAME + 100 + n
        support.add_scheduled(
            reads_world.engine, game, STARTS, home=reads_world.home, away=reads_world.away
        )
        _pick_on(reads_world, me, game, "away")
    large, large_count = reads_api.count("/predictions/me/picks", as_=me)
    assert len(large.json()["picks"]) == 25
    assert large_count == small_count

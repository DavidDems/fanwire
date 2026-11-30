"""PREDICTIONS-005: the leaderboards' keyset paging and its cursor.

50 entries a page. next_before_rank is null on the last page, otherwise the
cursor of the page's last row: the URL-safe base64, without padding, of the
compact JSON array [points, accuracy rounded to 4 places or null, casefolded
username, user_id]. before_rank returns the rows whose sort key comes after
the cursor's, so a tie split across two pages keeps its shared rank on both
and no row is repeated or skipped. A cursor that does not decode is 422
{"detail": "bad_cursor"}.
"""

from __future__ import annotations

import base64
import json
from urllib.parse import quote

import pytest

from tests.predictions import support

FOLLOWING = "board=points&period=month&key=2027-01&scope=following"
GLOBAL = "board=points&period=month&key=2027-01&scope=global"
_BAD_CURSOR = {"detail": "bad_cursor"}

# Written out of their sort order, so the case-folded name decides.
_TIE = ("Delta", "alpha", "Charlie", "bravo")


def _decode(cursor: str) -> list:
    assert "=" not in cursor
    assert set(cursor) <= set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"), (
        cursor
    )
    raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode()
    value = json.loads(raw)
    assert raw == json.dumps(value, separators=(",", ":")), "not compact JSON"
    return value


def _encode(value) -> str:
    raw = json.dumps(value, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _page(api, query: str, viewer, cursor: str | None = None):
    url = f"/predictions/leaderboards?{query}"
    if cursor is not None:
        url += f"&before_rank={quote(cursor)}"
    response = api.get(url, as_=viewer)
    assert response.status_code == 200, response.text
    return response.json()


def _key(entry) -> list:
    return [
        entry["points"],
        entry["accuracy"],
        entry["user"]["username"].casefold(),
        entry["user"]["id"],
    ]


@pytest.fixture()
def crowd(reads_world):
    """The viewer and 54 users they follow, 55 rows: 48 distinct scores,
    then a four-way tie on rows 49-52 (rank 49), then 3 more. Every user has
    one won pick plus a ledger row that sets their points; returns the
    viewer and the expected (username, rank, points) in order."""
    engine, team = reads_world.engine, reads_world.home
    rows: list[tuple[str, int]] = []
    for i in range(48):
        rows.append((f"lead{i:02d}", 1000 - 10 * i))
    rows.extend((name, 500) for name in _TIE)
    for i in range(3):
        rows.append((f"tail{i}", 400 - 10 * i))

    users = {}
    for name, points in rows:
        user = support.add_member(engine, name)
        (pick,) = support.add_picks(engine, user_id=user.id, team_id=team, status="won", n=1)
        support.add_ledger(engine, pick, points - 10)
        users[name] = user
    viewer = users["lead10"]
    support.follow(engine, viewer.id, *(u.id for name, u in users.items() if name != "lead10"))

    ordered = sorted(rows, key=lambda row: (-row[1], row[0].casefold()))
    expected = []
    for name, points in ordered:
        rank = 1 + sum(1 for _, other in rows if other > points)
        expected.append((name, rank, points))
    return viewer, expected


def _rows(body) -> list[tuple[str, int, int]]:
    return [(e["user"]["username"], e["rank"], e["points"]) for e in body["entries"]]


def test_two_pages_split_a_tie_without_a_repeat_or_a_skip(reads_world, reads_api, crowd):
    viewer, expected = crowd
    first = _page(reads_api, FOLLOWING, viewer)
    assert len(first["entries"]) == 50
    assert _rows(first) == expected[:50]
    assert [name for name, _, _ in expected[48:52]] == ["alpha", "bravo", "Charlie", "Delta"]
    assert [rank for _, rank, _ in expected[48:52]] == [49, 49, 49, 49]

    cursor = first["next_before_rank"]
    assert cursor is not None
    assert _decode(cursor) == _key(first["entries"][-1])
    assert _decode(cursor) == [500, 1.0, "bravo", first["entries"][-1]["user"]["id"]]

    second = _page(reads_api, FOLLOWING, viewer, cursor)
    assert _rows(second) == expected[50:]
    assert second["next_before_rank"] is None
    assert second["entries"][0]["rank"] == 49

    shown = [e["user"]["id"] for e in first["entries"] + second["entries"]]
    assert len(shown) == len(set(shown)) == 55


def test_me_is_on_every_page(reads_world, reads_api, crowd):
    viewer, _ = crowd
    first = _page(reads_api, FOLLOWING, viewer)
    second = _page(reads_api, FOLLOWING, viewer, first["next_before_rank"])
    assert first["me"]["rank"] == second["me"]["rank"] == 11
    assert first["me"]["user"]["id"] == viewer.id


def test_a_cursor_inside_the_tie_resumes_after_its_row(reads_world, reads_api, crowd):
    viewer, expected = crowd
    first = _page(reads_api, FOLLOWING, viewer)
    by_name = {e["user"]["username"]: e for e in first["entries"]}
    cursor = _encode(_key(by_name["alpha"]))
    page = _page(reads_api, FOLLOWING, viewer, cursor)
    assert _rows(page) == expected[49:]
    assert page["next_before_rank"] is None


def test_a_cursor_for_a_row_that_is_gone_still_pages(reads_world, reads_api, crowd):
    # A key between bravo and Charlie that no row holds (no user "c").
    viewer, expected = crowd
    page = _page(reads_api, FOLLOWING, viewer, _encode([500, 1.0, "c", 1]))
    assert _rows(page) == expected[50:]


def test_a_cursor_past_the_last_row_is_an_empty_last_page(reads_world, reads_api, crowd):
    viewer, _ = crowd
    page = _page(reads_api, FOLLOWING, viewer, _encode([-1, 0.0, "zzz", 10**9]))
    assert page["entries"] == []
    assert page["next_before_rank"] is None


def test_a_single_page_has_no_cursor(reads_world, reads_api):
    user = support.add_member(reads_world.engine, "solo")
    support.add_record(reads_world.engine, user_id=user.id, team_id=reads_world.home, won=15)
    body = _page(reads_api, GLOBAL, None)
    assert len(body["entries"]) == 1
    assert body["next_before_rank"] is None


def test_exactly_fifty_rows_is_one_page(reads_world, reads_api):
    engine, team = reads_world.engine, reads_world.home
    viewer = support.add_member(engine, "viewer")
    support.add_record(engine, user_id=viewer.id, team_id=team, won=1)
    others = []
    for i in range(49):
        user = support.add_member(engine, f"f{i:02d}")
        support.add_record(engine, user_id=user.id, team_id=team, won=1)
        others.append(user.id)
    support.follow(engine, viewer.id, *others)
    body = _page(reads_api, FOLLOWING, viewer)
    assert len(body["entries"]) == 50
    assert body["next_before_rank"] is None


def test_the_cursor_carries_a_null_accuracy_and_a_non_ascii_name(reads_world, reads_api):
    # Decoding only: a well-formed key that sorts after every row.
    viewer = support.add_member(reads_world.engine, "viewer")
    support.add_record(reads_world.engine, user_id=viewer.id, team_id=reads_world.home, won=1)
    page = _page(reads_api, FOLLOWING, viewer, _encode([-5, None, "straße", 7]))
    assert page["entries"] == []


@pytest.mark.parametrize(
    "cursor",
    [
        "!!!not-base64!!!",
        _encode("just a string"),
        _encode({"points": 1}),
        _encode([1, 0.5, "x"]),
        _encode([1, 0.5, "x", 2, 3]),
        base64.urlsafe_b64encode(b"not json").rstrip(b"=").decode(),
    ],
    ids=["not_base64", "a_string", "an_object", "three_items", "five_items", "not_json"],
)
def test_a_cursor_that_does_not_decode_is_bad_cursor(reads_world, reads_api, cursor):
    viewer = support.add_member(reads_world.engine, "viewer")
    for query, as_ in ((GLOBAL, None), (FOLLOWING, viewer)):
        url = f"/predictions/leaderboards?{query}&before_rank={quote(cursor)}"
        response = reads_api.get(url, as_=as_)
        assert response.status_code == 422, (query, response.text)
        assert response.json() == _BAD_CURSOR

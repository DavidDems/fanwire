"""FEED-004 (ADR 0056): GET /feed?cursor=&limit= serves the seeded
weighted-random home sequence, end to end through the route.

Two lanes: `followed` (the viewer's active followed ids plus the viewer) and
`other` (the rest); a guest, or a viewer following nobody active, has only
`other`. Position p takes `other` when p % 3 == 2, else `followed`, by global
position across pages; a dry lane is refilled from the other. The response is
HomeFeedPage {items, next_cursor, end, reset}: `end` is "exhausted" when both
lanes are empty and "capped" at position 100; `next_cursor` is null exactly
when `end` is set. `reset` is true only when a supplied cursor's followed-set
hash no longer matches, and the page is then a fresh first page.

Same harness as test_routes.py: a throwaway app holding the feed router,
get_session and get_optional_current_user overridden (the deactivated-viewer
case runs the real get_optional_current_user chain instead).
"""

from __future__ import annotations

import base64
import dataclasses
import json
from datetime import UTC, date, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import delete, event

from app.db import Base, make_engine, make_session_factory
from app.dependencies import get_session
from app.events.models import Game, Team
from app.feed.cursor import HomeFeedCursor
from app.feed.routes import router
from app.posts.models import Post, PostLike
from app.users.auth import FakeTokenVerifier, VerifiedIdentity
from app.users.dependencies import get_optional_current_user, get_token_verifier
from app.users.models import Follow, User
from tests.clear_tables import clear_tables

PAGE_FIELDS = {"items", "next_cursor", "end", "reset"}


@pytest.fixture()
def session_factory(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield make_session_factory(engine)
    clear_tables(engine)
    engine.dispose()


@pytest.fixture()
def app(session_factory):
    app = FastAPI()
    app.include_router(router)

    def _get_session_override():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_session] = _get_session_override
    app.dependency_overrides[get_optional_current_user] = lambda: None
    return app


@pytest.fixture()
def client(app):
    return TestClient(app)


def _as_viewer(app, user: User | None) -> None:
    app.dependency_overrides[get_optional_current_user] = lambda: user


def _user(session, username: str, **attrs) -> User:
    user = User(
        cognito_sub=f"sub-{username}", username=username, date_of_birth=date(1990, 1, 1), **attrs
    )
    session.add(user)
    session.commit()
    return user


def _posts(session, author: User, n: int, **fields) -> list[int]:
    posts = [Post(author_id=author.id, text=f"{author.username} {i}", **fields) for i in range(n)]
    session.add_all(posts)
    session.commit()
    return [post.id for post in posts]


def _follow(session, follower: User, *followed: User) -> None:
    session.add_all([Follow(follower_user_id=follower.id, followed_user_id=f.id) for f in followed])
    session.commit()


def _get(client, *, cursor: str | None = None, limit: int | None = None, headers=None) -> dict:
    params: dict[str, object] = {}
    if cursor is not None:
        params["cursor"] = cursor
    if limit is not None:
        params["limit"] = limit
    response = client.get("/feed", params=params, headers=headers or {})
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == PAGE_FIELDS
    assert (body["next_cursor"] is None) is (body["end"] is not None), body
    return body


def _ids(page: dict) -> list[int]:
    return [item["id"] for item in page["items"]]


def _authors(page: dict) -> list[int]:
    return [item["author"]["id"] for item in page["items"]]


def _walk(client, *, limit: int, cursor: str | None = None, max_pages: int = 200) -> list[dict]:
    """Every page from `cursor` (a fresh sequence when None) to the one
    carrying `end`."""
    pages = []
    for _ in range(max_pages):
        page = _get(client, cursor=cursor, limit=limit)
        pages.append(page)
        if page["end"] is not None:
            return pages
        cursor = page["next_cursor"]
    raise AssertionError("GET /feed never set `end`")


def _decode(cursor: str) -> HomeFeedCursor:
    return HomeFeedCursor.decode(cursor)


def _forge(cursor: str, **changes) -> str:
    return dataclasses.replace(_decode(cursor), **changes).encode()


def _followed_slot(position: int) -> bool:
    """ADR 0056 item 3, written out by hand: slots 2, 5, 8, ... are `other`."""
    return position % 3 != 2


# --- the response ----------------------------------------------------------------


def test_a_guest_gets_a_home_feed_page(client, session_factory):
    with session_factory() as session:
        author = _user(session, "shape_author")
        ids = _posts(session, author, 3)

    page = _get(client)

    assert sorted(_ids(page)) == sorted(ids)
    assert page["end"] == "exhausted"
    assert page["next_cursor"] is None
    assert page["reset"] is False


def test_an_empty_pool_is_exhausted_at_once(client):
    page = _get(client)

    assert page == {"items": [], "next_cursor": None, "end": "exhausted", "reset": False}


def test_a_signed_in_viewer_gets_a_home_feed_page_on_the_same_route(app, client, session_factory):
    with session_factory() as session:
        viewer = _user(session, "shape_viewer")
        author = _user(session, "shape_followed")
        _follow(session, viewer, author)
        ids = _posts(session, author, 2)
    _as_viewer(app, viewer)

    page = _get(client)

    assert sorted(_ids(page)) == sorted(ids)
    assert page["end"] == "exhausted"
    assert page["reset"] is False


def test_items_still_carry_data_link_preview(client, session_factory):
    with session_factory() as session:
        home = Team(
            nba_team_id=1610612911,
            name="Home",
            abbreviation="HOM",
            conference="East",
            division="Atlantic",
        )
        away = Team(
            nba_team_id=1610612912,
            name="Away",
            abbreviation="AWY",
            conference="West",
            division="Pacific",
        )
        session.add_all([home, away])
        session.commit()
        game = Game(
            nba_game_id=22500911,
            home_team_id=home.id,
            away_team_id=away.id,
            date=datetime(2026, 1, 1, tzinfo=UTC),
            season="2025-26",
            home_score=101,
            away_score=99,
        )
        session.add(game)
        session.commit()
        author = _user(session, "preview_author")
        _posts(session, author, 1, linked_game_id=game.id)
        _posts(session, author, 1)

    page = _get(client)

    assert len(page["items"]) == 2
    assert all("data_link_preview" in item for item in page["items"])
    [linked] = [item for item in page["items"] if item["data_link"] is not None]
    assert linked["data_link_preview"]["type"] == "game_final"
    assert linked["data_link_preview"]["game_id"] == game.id


# --- limit ---------------------------------------------------------------------


def test_the_default_limit_is_4(client, session_factory):
    with session_factory() as session:
        _posts(session, _user(session, "limit_author"), 10)

    page = _get(client)

    assert len(page["items"]) == 4
    assert page["end"] is None
    assert page["next_cursor"] is not None


@pytest.mark.parametrize("limit", [1, 50])
def test_limits_1_and_50_are_accepted(client, session_factory, limit):
    with session_factory() as session:
        _posts(session, _user(session, "limit_edge_author"), 60)

    assert len(_get(client, limit=limit)["items"]) == limit


@pytest.mark.parametrize("limit", [0, -1, 51])
def test_a_limit_outside_1_to_50_is_422(client, limit):
    assert client.get("/feed", params={"limit": limit}).status_code == 422


# --- the cursor ---------------------------------------------------------------


@pytest.fixture()
def big_world(app, session_factory):
    """A signed-in viewer who follows `friend`; `friend` and the viewer have
    15 posts between them, two strangers 15 more."""
    with session_factory() as session:
        viewer = _user(session, "big_viewer")
        friend = _user(session, "big_friend")
        strangers = [_user(session, f"big_stranger_{n}") for n in range(2)]
        _follow(session, viewer, friend)
        followed = _posts(session, friend, 12) + _posts(session, viewer, 3)
        other = _posts(session, strangers[0], 8) + _posts(session, strangers[1], 7)
    _as_viewer(app, viewer)
    return viewer, {friend.id, viewer.id}, set(followed), set(other)


def test_the_same_cursor_answers_the_same_page(client, big_world):
    cursor = _get(client, limit=3)["next_cursor"]

    first = _get(client, cursor=cursor, limit=4)
    second = _get(client, cursor=cursor, limit=4)

    assert _ids(first) == _ids(second)
    assert first == second


@pytest.mark.parametrize(("step", "pages"), [(4, 3), (1, 12), (5, 4), (3, 7)])
def test_paging_gives_what_one_request_of_the_combined_length_gives(client, big_world, step, pages):
    start = _get(client, limit=1)["next_cursor"]

    walked: list[int] = []
    cursor = start
    for _ in range(pages):
        page = _get(client, cursor=cursor, limit=step)
        walked += _ids(page)
        cursor = page["next_cursor"]
    whole = _get(client, cursor=start, limit=step * pages)

    assert walked == _ids(whole)
    assert len(walked) == step * pages


def test_a_page_weighs_the_pool_once_for_both_lanes(client, big_world, session_factory):
    """Weighing reads every post, like, reply and repost, so it is a page's
    dearest step: one statement, on the first page and on the next."""
    statements: list[str] = []

    def record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    def weighings() -> int:
        count = sum("hashtextextended" in statement for statement in statements)
        statements.clear()
        return count

    engine = session_factory.kw["bind"]
    event.listen(engine, "before_cursor_execute", record)
    try:
        cursor = _get(client)["next_cursor"]
        first_page = weighings()
        _get(client, cursor=cursor)
        next_page = weighings()
    finally:
        event.remove(engine, "before_cursor_execute", record)

    assert (first_page, next_page) == (1, 1)


def test_two_requests_without_a_cursor_get_different_orders(client, session_factory):
    with session_factory() as session:
        _posts(session, _user(session, "seed_author_a"), 12)
        _posts(session, _user(session, "seed_author_b"), 12)

    first = _get(client, limit=20)
    second = _get(client, limit=20)

    assert _ids(first) != _ids(second)
    assert _decode(first["next_cursor"]).seed != _decode(second["next_cursor"]).seed


def test_the_next_cursor_carries_the_global_position(client, big_world):
    first = _get(client, limit=3)
    second = _get(client, cursor=first["next_cursor"], limit=5)

    assert _decode(first["next_cursor"]).position == 3
    assert _decode(second["next_cursor"]).position == 8
    assert _decode(second["next_cursor"]).seed == _decode(first["next_cursor"]).seed


@pytest.mark.parametrize(
    "raw",
    [
        "not-a-cursor",
        "!!!!",
        "e30",  # base64url of "{}"
        base64.urlsafe_b64encode(b"[1, 2, 3]").decode().rstrip("="),
        base64.urlsafe_b64encode(json.dumps({"seed": "x"}).encode()).decode().rstrip("="),
        "A" * 5000,
    ],
)
def test_a_cursor_that_does_not_decode_is_422(client, session_factory, raw):
    with session_factory() as session:
        _posts(session, _user(session, "bad_cursor_author"), 3)

    response = client.get("/feed", params={"cursor": raw})

    assert response.status_code == 422


@pytest.mark.parametrize("position", [100, 101, -1, 10**9])
def test_a_cursor_at_or_past_the_cap_or_negative_is_422(client, big_world, position):
    cursor = _get(client, limit=2)["next_cursor"]

    response = client.get("/feed", params={"cursor": _forge(cursor, position=position)})

    assert response.status_code == 422


@pytest.mark.parametrize("key", ["nan", "inf", "-inf", "not-a-number", ""])
def test_a_cursor_whose_lane_key_is_not_a_finite_number_is_422(client, big_world, key):
    cursor = _get(client, limit=4)["next_cursor"]

    forged = _forge(cursor, other_after=(key, 1), followed_after=(key, 1))
    response = client.get("/feed", params={"cursor": forged})

    assert response.status_code == 422


def test_home_feed_cursor_decode_refuses_garbage():
    with pytest.raises(ValueError):
        HomeFeedCursor.decode("not-a-cursor")


def test_home_feed_cursor_round_trips(client, big_world):
    raw = _get(client, limit=5)["next_cursor"]
    cursor = _decode(raw)

    assert cursor.position == 5
    assert cursor.followed_after is not None
    assert cursor.other_after is not None
    assert HomeFeedCursor.decode(cursor.encode()) == cursor


# --- lanes and the slot pattern ----------------------------------------------------


def test_slots_follow_the_two_in_three_pattern_across_pages(client, big_world):
    _, followed_authors, _, _ = big_world

    pages = [_get(client, limit=4)]
    for _ in range(2):
        pages.append(_get(client, cursor=pages[-1]["next_cursor"], limit=4))

    authors = [author for page in pages for author in _authors(page)]
    assert len(authors) == 12
    lanes = [author in followed_authors for author in authors]
    assert lanes == [_followed_slot(p) for p in range(12)]
    assert lanes.count(True) == 8
    for page in pages:
        assert [a in followed_authors for a in _authors(page)].count(True) in (2, 3)


@pytest.mark.parametrize("limit", [5, 7])
def test_the_pattern_is_by_global_position_whatever_the_limit(client, big_world, limit):
    _, followed_authors, _, _ = big_world

    first = _get(client, limit=limit)
    second = _get(client, cursor=first["next_cursor"], limit=limit)

    authors = _authors(first) + _authors(second)
    assert [a in followed_authors for a in authors] == [_followed_slot(p) for p in range(2 * limit)]


def test_a_full_walk_shows_every_pool_post_once(client, big_world):
    _, _, followed, other = big_world

    pages = _walk(client, limit=4)

    ids = [i for page in pages for i in _ids(page)]
    assert len(ids) == len(set(ids))
    assert set(ids) == followed | other
    assert pages[-1]["end"] == "exhausted"
    assert all(len(page["items"]) == 4 for page in pages[:-1])


def test_a_viewer_who_follows_only_an_account_with_no_posts_sees_the_whole_pool(
    app, client, session_factory
):
    """The regression ADR 0056 exists for: the old feed was empty here."""
    with session_factory() as session:
        viewer = _user(session, "quiet_viewer")
        quiet = _user(session, "quiet_followed")
        _follow(session, viewer, quiet)
        a, b = _user(session, "quiet_stranger_a"), _user(session, "quiet_stranger_b")
        pool = set(_posts(session, a, 6) + _posts(session, b, 4))
        top = session.get(Post, min(pool))
        reply = Post(author_id=b.id, text="liked reply", is_reply=True, parent_post_id=top.id)
        session.add(reply)
        session.commit()
        session.add(PostLike(user_id=a.id, post_id=reply.id))
        session.commit()
        pool.add(reply.id)
    _as_viewer(app, viewer)

    pages = _walk(client, limit=4)

    ids = [i for page in pages for i in _ids(page)]
    assert sorted(ids) == sorted(pool)
    assert all(page["end"] is None for page in pages[:-1])
    assert all(len(page["items"]) == 4 for page in pages[:-1])
    assert pages[-1]["end"] == "exhausted"
    assert pages[-1]["next_cursor"] is None


def test_a_dry_followed_lane_is_refilled_from_other(app, client, session_factory):
    with session_factory() as session:
        viewer = _user(session, "dry_f_viewer")
        friend = _user(session, "dry_f_friend")
        _follow(session, viewer, friend)
        followed = set(_posts(session, friend, 2))
        other = set(_posts(session, _user(session, "dry_f_stranger"), 9))
    _as_viewer(app, viewer)

    pages = _walk(client, limit=4)

    ids = [i for page in pages for i in _ids(page)]
    assert sorted(ids) == sorted(followed | other)
    assert [len(page["items"]) for page in pages] == [4, 4, 3]
    # Slots 0 and 1 are followed and that lane holds exactly two posts.
    assert set(ids[:2]) == followed
    assert pages[-1]["end"] == "exhausted"


def test_a_dry_other_lane_is_refilled_from_followed(app, client, session_factory):
    with session_factory() as session:
        viewer = _user(session, "dry_o_viewer")
        friend = _user(session, "dry_o_friend")
        _follow(session, viewer, friend)
        followed = set(_posts(session, friend, 9))
        [lone] = _posts(session, _user(session, "dry_o_stranger"), 1)
    _as_viewer(app, viewer)

    pages = _walk(client, limit=4)

    ids = [i for page in pages for i in _ids(page)]
    assert sorted(ids) == sorted(followed | {lone})
    assert [len(page["items"]) for page in pages] == [4, 4, 2]
    assert ids[2] == lone
    assert pages[-1]["end"] == "exhausted"


def test_a_guest_has_only_the_other_lane_and_sees_the_whole_pool(client, session_factory):
    with session_factory() as session:
        pool = set(_posts(session, _user(session, "guest_a"), 5))
        pool |= set(_posts(session, _user(session, "guest_b"), 6))

    pages = _walk(client, limit=4)

    ids = [i for page in pages for i in _ids(page)]
    assert sorted(ids) == sorted(pool)
    assert [len(page["items"]) for page in pages] == [4, 4, 3]
    assert pages[-1]["end"] == "exhausted"


def test_a_viewer_following_nobody_sees_the_whole_pool_with_their_own_posts(
    app, client, session_factory
):
    with session_factory() as session:
        viewer = _user(session, "lonely_viewer")
        pool = set(_posts(session, viewer, 2)) | set(_posts(session, _user(session, "lonely_x"), 5))
    _as_viewer(app, viewer)

    pages = _walk(client, limit=4)

    assert sorted(i for page in pages for i in _ids(page)) == sorted(pool)


def test_the_pool_leaves_out_hidden_posts(app, client, session_factory):
    with session_factory() as session:
        viewer = _user(session, "hidden_viewer")
        friend = _user(session, "hidden_friend")
        gone = _user(session, "hidden_gone")
        _follow(session, viewer, friend, gone)
        visible = set(_posts(session, friend, 3))
        _posts(session, friend, 2, deleted_at=datetime.now(UTC))
        _posts(session, gone, 2)
        top = session.get(Post, min(visible))
        session.add(Post(author_id=friend.id, text="unliked", is_reply=True, parent_post_id=top.id))
        gone.deleted_at = datetime.now(UTC)
        session.commit()
    _as_viewer(app, viewer)

    pages = _walk(client, limit=50)

    assert sorted(i for page in pages for i in _ids(page)) == sorted(visible)


# --- the viewer's preferred team ---------------------------------------------------
#
# A team-linked post weighs 1.5x its plain twin, so it is first in a two-post
# race 60% of the time (a / (a + b), the keys being an exponential race). The
# seed is forged to 1..600 in turn, so the result is fixed for a given set of
# ids: about 360 wins against 240, five standard deviations clear of a tie.


def test_the_viewers_preferred_team_boosts_its_posts(app, client, session_factory):
    with session_factory() as session:
        home = Team(
            nba_team_id=1610612921,
            name="Boosted",
            abbreviation="BST",
            conference="East",
            division="Atlantic",
        )
        away = Team(
            nba_team_id=1610612922,
            name="Rival",
            abbreviation="RVL",
            conference="West",
            division="Pacific",
        )
        session.add_all([home, away])
        session.commit()
        game = Game(
            nba_game_id=22500921,
            home_team_id=home.id,
            away_team_id=away.id,
            date=datetime(2026, 1, 1, tzinfo=UTC),
            season="2025-26",
            home_score=101,
            away_score=99,
        )
        session.add(game)
        session.commit()
        viewer = _user(session, "team_viewer", preferred_team_id=home.id)
        author = _user(session, "team_author")
        twin = Post(author_id=author.id, text="plain")
        linked = Post(author_id=author.id, text="linked", linked_game_id=game.id)
        session.add_all([twin, linked])
        session.commit()
    _as_viewer(app, viewer)
    start = _get(client, limit=1)["next_cursor"]
    wins = {twin.id: 0, linked.id: 0}

    for seed in range(1, 601):
        cursor = _forge(start, seed=seed, position=0, followed_after=None, other_after=None)
        [first] = _ids(_get(client, cursor=cursor, limit=1))
        wins[first] += 1

    assert wins[linked.id] > wins[twin.id], wins


# --- the cap ------------------------------------------------------------------------


@pytest.fixture()
def capped_pool(session_factory):
    with session_factory() as session:
        return set(_posts(session, _user(session, "cap_a"), 60)) | set(
            _posts(session, _user(session, "cap_b"), 45)
        )


def test_a_pool_over_100_ends_capped_after_25_pages_of_4(client, capped_pool):
    pages = _walk(client, limit=4)

    assert len(pages) == 25
    assert all(len(page["items"]) == 4 for page in pages)
    assert all(page["end"] is None for page in pages[:-1])
    assert pages[-1]["end"] == "capped"
    assert pages[-1]["next_cursor"] is None
    ids = [i for page in pages for i in _ids(page)]
    assert len(set(ids)) == 100
    assert set(ids) <= capped_pool


def test_two_pages_of_50_reach_the_cap(client, capped_pool):
    first = _get(client, limit=50)
    second = _get(client, cursor=first["next_cursor"], limit=50)

    assert len(first["items"]) == 50
    assert first["end"] is None
    assert len(second["items"]) == 50
    assert second["end"] == "capped"
    assert second["next_cursor"] is None


def test_a_page_is_clipped_at_the_cap(client, capped_pool):
    pages = _walk(client, limit=30)

    assert [len(page["items"]) for page in pages] == [30, 30, 30, 10]
    assert pages[-1]["end"] == "capped"


def test_position_99_answers_one_post_then_capped(client, capped_pool):
    cursor = _get(client, limit=4)["next_cursor"]

    page = _get(client, cursor=_forge(cursor, position=99), limit=4)

    assert len(page["items"]) == 1
    assert page["end"] == "capped"
    assert page["next_cursor"] is None


# --- reset ----------------------------------------------------------------------------


@pytest.fixture()
def follow_world(app, session_factory):
    with session_factory() as session:
        viewer = _user(session, "reset_viewer")
        friend = _user(session, "reset_friend")
        newcomer = _user(session, "reset_newcomer")
        _follow(session, viewer, friend)
        _posts(session, friend, 8)
        _posts(session, newcomer, 8)
        _posts(session, _user(session, "reset_stranger"), 8)
    _as_viewer(app, viewer)
    return session_factory, viewer, friend, newcomer


def _assert_fresh_first_page(page: dict, old_cursor: str) -> None:
    assert page["reset"] is True
    assert len(page["items"]) == 4
    new = _decode(page["next_cursor"])
    old = _decode(old_cursor)
    assert new.position == 4
    assert new.seed != old.seed
    assert new.follows_hash != old.follows_hash


def test_an_unchanged_followed_set_does_not_reset(client, follow_world):
    cursor = _get(client, limit=4)["next_cursor"]

    page = _get(client, cursor=cursor, limit=4)

    assert page["reset"] is False
    assert _decode(page["next_cursor"]).position == 8
    assert _decode(page["next_cursor"]).seed == _decode(cursor).seed


def test_a_follow_after_the_cursor_was_minted_resets(client, follow_world):
    factory, viewer, _, newcomer = follow_world
    cursor = _get(client, limit=4)["next_cursor"]
    with factory() as session:
        _follow(session, viewer, newcomer)

    page = _get(client, cursor=cursor, limit=4)

    _assert_fresh_first_page(page, cursor)


def test_an_unfollow_after_the_cursor_was_minted_resets(client, follow_world):
    factory, viewer, friend, _ = follow_world
    cursor = _get(client, limit=4)["next_cursor"]
    with factory() as session:
        session.execute(
            delete(Follow).where(
                Follow.follower_user_id == viewer.id, Follow.followed_user_id == friend.id
            )
        )
        session.commit()

    page = _get(client, cursor=cursor, limit=4)

    _assert_fresh_first_page(page, cursor)


def test_a_followed_account_deactivating_resets(client, follow_world):
    factory, _, friend, _ = follow_world
    cursor = _get(client, limit=4)["next_cursor"]
    with factory() as session:
        session.get(User, friend.id).deleted_at = datetime.now(UTC)
        session.commit()

    page = _get(client, cursor=cursor, limit=4)

    _assert_fresh_first_page(page, cursor)


def test_a_guest_cursor_sent_by_a_viewer_who_follows_someone_resets(app, client, follow_world):
    _, viewer, _, _ = follow_world
    _as_viewer(app, None)
    guest_cursor = _get(client, limit=4)["next_cursor"]
    _as_viewer(app, viewer)

    page = _get(client, cursor=guest_cursor, limit=4)

    _assert_fresh_first_page(page, guest_cursor)


def test_a_guest_cursor_stays_valid_for_a_guest(app, client, follow_world):
    _as_viewer(app, None)
    cursor = _get(client, limit=4)["next_cursor"]

    page = _get(client, cursor=cursor, limit=4)

    assert page["reset"] is False
    assert _decode(page["next_cursor"]).position == 8


def test_a_first_page_never_resets(client, follow_world):
    assert _get(client, limit=4)["reset"] is False


# --- a deactivated viewer is a guest ---------------------------------------------------


def test_a_deactivated_viewer_gets_the_guest_sequence(app, client, session_factory):
    """Through the real get_optional_current_user: the deactivated caller's
    valid token is a guest, so a guest cursor neither resets nor changes."""
    with session_factory() as session:
        viewer = _user(session, "deact_viewer")
        friend = _user(session, "deact_friend")
        _follow(session, viewer, friend)
        _posts(session, friend, 6)
        _posts(session, _user(session, "deact_stranger"), 6)
        session.get(User, viewer.id).deleted_at = datetime.now(UTC)
        session.commit()
    guest_cursor = _get(client, limit=2)["next_cursor"]
    del app.dependency_overrides[get_optional_current_user]
    app.dependency_overrides[get_token_verifier] = lambda: FakeTokenVerifier(
        VerifiedIdentity(sub="sub-deact_viewer", auth_time=int(datetime.now(UTC).timestamp()))
    )
    token = {"Authorization": "Bearer deactivated-token"}

    as_deactivated = _get(client, cursor=guest_cursor, limit=50, headers=token)
    as_guest = _get(client, cursor=guest_cursor, limit=50)

    assert as_deactivated["reset"] is False
    assert as_deactivated == as_guest


def test_an_invalid_token_is_still_401(app, client):
    del app.dependency_overrides[get_optional_current_user]
    app.dependency_overrides[get_token_verifier] = lambda: FakeTokenVerifier(None)

    response = client.get("/feed", headers={"Authorization": "Bearer bad-token"})

    assert response.status_code == 401

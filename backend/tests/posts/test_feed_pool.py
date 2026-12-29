"""FEED-004 (ADR 0056 items 1, 2, 4, 5, 7, 11, 14): app.posts.service.
query_feed_lanes, the home feed's pool read beside query_feed_posts.

One lane's candidates in ascending (key, id), key = -ln(u) / w with
u = (|hashtextextended(seed || ':' || id, 0)| + 1) / 2^63 and w the weight
of app.feed.weights.post_weight, computed in SQL from the FeedWeights it is
given. The hash is pinned against fixed numbers, and every candidate's key
and weight are recomputed here in Python, so SQL and Python cannot drift.

The pool is exactly what query_feed_posts admits. Counts leave out
soft-deleted authors; a plain repost carries its original's counts.

Real Postgres (hashtextextended, ln and float8 text are Postgres behaviour).
"""

from __future__ import annotations

import math
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import text

from app.db import make_session_factory
from app.feed.weights import FEED_WEIGHTS, post_weight
from app.media.models import Media, MediaStatus
from app.posts.models import EventMention, Post, PostLike
from app.posts.service import (
    FeedCandidate,
    FeedLane,
    FeedWeights,
    like_counts,
    query_feed_lanes,
    query_feed_posts,
)
from app.users.models import User
from tests.clear_tables import clear_tables
from tests.events.players_support import (
    add_game,
    add_line,
    add_player,
    add_team,
    make_players_engine,
)

NOW = datetime(2026, 6, 1, 12, 0, tzinfo=UTC)


@pytest.fixture()
def session_factory(postgres_url):
    engine = make_players_engine(postgres_url)
    yield make_session_factory(engine)
    clear_tables(engine)
    engine.dispose()


def _user(session, username: str, **attrs) -> User:
    user = User(
        cognito_sub=f"sub-{username}",
        username=username,
        date_of_birth=date(1990, 1, 1),
        **attrs,
    )
    session.add(user)
    session.commit()
    return user


def _post(session, author: User, *, hours_old: float = 48.0, **fields) -> Post:
    values = {"text": "a post", **fields}
    post = Post(author_id=author.id, created_at=NOW - timedelta(hours=hours_old), **values)
    session.add(post)
    session.commit()
    return post


def _like(session, post: Post, *likers: User) -> None:
    session.add_all([PostLike(user_id=liker.id, post_id=post.id) for liker in likers])
    session.commit()


def _lane(
    session,
    *,
    seed: int = 1,
    author_ids=None,
    exclude_author_ids=None,
    boosted_game_ids=None,
    weights: FeedWeights = FEED_WEIGHTS,
    after: tuple[str, int] | None = None,
    limit: int = 100,
) -> list[FeedCandidate]:
    [candidates] = query_feed_lanes(
        session,
        seed=seed,
        lanes=[FeedLane(author_ids, exclude_author_ids, after)],
        boosted_game_ids=boosted_game_ids,
        weights=weights,
        now=NOW,
        limit=limit,
    )
    return candidates


def _ids(candidates: list[FeedCandidate]) -> list[int]:
    return [candidate.post.id for candidate in candidates]


def _hash(session, seed: int, post_id: int) -> int:
    return session.scalar(text("SELECT hashtextextended(:s, 0)"), {"s": f"{seed}:{post_id}"})


def _expected_key(session, seed: int, post_id: int, weight: float) -> float:
    h = _hash(session, seed, post_id)
    return -math.log((abs(float(h)) + 1) / 2.0**63) / weight


def _age_hours(post: Post) -> float:
    return (NOW - post.created_at).total_seconds() / 3600


@pytest.fixture()
def mixed_pool(session_factory):
    """Twelve plain posts by three authors at different ages, some liked,
    replied to (with liked replies, so they are in the pool) and reposted."""
    with session_factory() as session:
        authors = [_user(session, f"pool_author_{n}") for n in range(3)]
        likers = [_user(session, f"pool_liker_{n}") for n in range(4)]
        posts = []
        for n in range(12):
            post = _post(session, authors[n % 3], hours_old=[1, 20, 30, 100, 300][n % 5])
            _like(session, post, *likers[: n % 4])
            posts.append(post)
        reply = _post(session, authors[1], text="reply", is_reply=True, parent_post_id=posts[0].id)
        _like(session, reply, likers[0])
        _post(session, authors[2], text="quote", is_repost=True, original_post_id=posts[3].id)
        _post(session, authors[0], text=None, is_repost=True, original_post_id=posts[5].id)
        return [author.id for author in authors]


# --- the hash ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("1:1", -3452849985614690916),
        ("1:2", 197834209239417768),
        ("7:42", 8180812834242366956),
        ("123456789:1000", 2439834145388853504),
        ("-5:3", -8509693613843207192),
    ],
)
def test_hashtextextended_is_the_pinned_function(session_factory, value, expected):
    """Characterizes the one hash the key is built on: a Postgres upgrade
    that changed it would reshuffle every live cursor."""
    with session_factory() as session:
        assert _hash(session, *map(int, value.rsplit(":", 1))) == expected


@pytest.mark.parametrize(
    ("value", "expected_key_at_weight_2"),
    [
        ("1:1", 0.4912703642860944),
        ("1:2", 1.9210333137495534),
        ("7:42", 0.059974593608255466),
    ],
)
def test_the_key_formula_on_fixed_hashes(session_factory, value, expected_key_at_weight_2):
    seed, post_id = map(int, value.split(":"))
    with session_factory() as session:
        assert _expected_key(session, seed, post_id, 2.0) == pytest.approx(
            expected_key_at_weight_2, rel=1e-12
        )


def _seed_with_draws(session, draws: dict[int, tuple[float, float]]) -> int:
    """The first seed that gives each of these post ids a u between its two
    bounds, as shares of the hash's range (2^63)."""
    seeds = set(range(1, 200_001))
    for post_id, (low, high) in draws.items():
        seeds &= set(
            session.scalars(
                text("""
                    SELECT seed FROM generate_series(1, 200000) AS seed
                    WHERE abs(CAST(hashtextextended(seed || ':' || CAST(:id AS text), 0) AS float8))
                        / power(2::float8, 63) BETWEEN :low AND :high
                """),
                {"id": str(post_id), "low": low, "high": high},
            )
        )
    return min(seeds)


def test_the_luckiest_draw_has_a_key_near_zero(session_factory):
    """u reaches 1, so a key starts at 0 whatever the weight. A scale above
    the hash's range adds the same amount to every -ln(u), which division by
    the weight turns into a head start for heavy posts."""
    with session_factory() as session:
        post = _post(session, _user(session, "lucky_author"))
        seed = _seed_with_draws(session, {post.id: (0.999, 1.0)})

        [candidate] = _lane(session, seed=seed)

    assert 0 <= float(candidate.key) * candidate.weight <= 0.0011


def test_a_light_post_with_the_luckiest_draw_beats_a_popular_one(session_factory):
    """The next post is chosen in proportion to its weight (ADR 0056 item 2),
    so an old post nobody liked can come before a fresh, popular one."""
    with session_factory() as session:
        author = _user(session, "chance_author")
        fans = [_user(session, f"chance_fan_{n}") for n in range(20)]
        popular = _post(session, author, hours_old=1.0)
        _like(session, popular, *fans)
        light = _post(session, author, hours_old=1000.0)
        # Light, weight 0.1: a key of 0.005 at most. Popular, weight 6: at least 0.008.
        seed = _seed_with_draws(session, {light.id: (0.9995, 1.0), popular.id: (0.65, 0.95)})

        assert _ids(_lane(session, seed=seed)) == [light.id, popular.id]


# --- key and weight: SQL agrees with Python -----------------------------------


@pytest.mark.parametrize("seed", [1, 42, 987654321])
def test_each_key_is_minus_ln_of_the_hash_over_the_weight(session_factory, mixed_pool, seed):
    with session_factory() as session:
        candidates = _lane(session, seed=seed)

        assert candidates
        for candidate in candidates:
            assert isinstance(candidate.key, str)
            expected = _expected_key(session, seed, candidate.post.id, candidate.weight)
            assert float(candidate.key) == pytest.approx(expected, rel=1e-9), candidate.post.id


def test_each_weight_is_post_weight_of_the_candidates_counts(session_factory, mixed_pool):
    with session_factory() as session:
        candidates = _lane(session)

        for candidate in candidates:
            expected = post_weight(
                likes=candidate.likes,
                replies=candidate.replies,
                reposts=candidate.reposts,
                age_hours=_age_hours(candidate.post),
                team_linked=candidate.team_linked,
            )
            assert candidate.weight == pytest.approx(expected, rel=1e-9), candidate.post.id


def test_the_weight_reads_its_constants_from_the_weights_argument(session_factory):
    """Three likes, one reply, two reposts, 72 hours old, team-linked, under
    deliberately different constants: (1 + 2 ln4 + 3 ln2 + 0.5 ln3) x
    max(0.2, 0.5^(72/36)) x 3. SQL that hard-codes ADR 0056's numbers fails."""
    weights = FeedWeights(
        like=2.0,
        reply=3.0,
        repost=0.5,
        half_life_hours=36.0,
        recency_floor=0.2,
        fresh_hours=24.0,
        fresh_boost=1.5,
        team_boost=3.0,
    )
    with session_factory() as session:
        author = _user(session, "w_author")
        fans = [_user(session, f"w_fan_{n}") for n in range(3)]
        home, away = add_team(session, "WHO"), add_team(session, "WAW")
        game = add_game(session, home=home, away=away, when=date(2026, 1, 1), season="2025-26")
        session.commit()
        post = _post(session, author, hours_old=72.0, linked_game_id=game.id)
        _like(session, post, *fans)
        _post(session, fans[0], text="r", is_reply=True, parent_post_id=post.id, hours_old=1)
        _post(session, fans[1], text="q1", is_repost=True, original_post_id=post.id, hours_old=1)
        _post(session, fans[2], text="q2", is_repost=True, original_post_id=post.id, hours_old=1)

        [candidate] = _lane(
            session, author_ids={author.id}, boosted_game_ids={game.id}, weights=weights
        )

    # max(0.2, 0.5^2 = 0.25) = 0.25; no fresh boost at 72 hours.
    base = 1 + 2.0 * math.log(4) + 3.0 * math.log(2) + 0.5 * math.log(3)
    assert (candidate.likes, candidate.replies, candidate.reposts) == (3, 1, 2)
    assert candidate.team_linked is True
    assert candidate.weight == pytest.approx(base * 0.25 * 3.0, rel=1e-9)


def test_a_plain_old_post_weighs_the_literal_value(session_factory):
    """Hand-checked: no counts, 72 hours old, not team-linked: 1 x 0.5 x 1."""
    with session_factory() as session:
        author = _user(session, "lit_author")
        _post(session, author, hours_old=72.0)
        fresh = _post(session, author, hours_old=0.0)

        by_id = {c.post.id: c for c in _lane(session)}

    assert by_id[fresh.id].weight == pytest.approx(1.5, rel=1e-9)
    assert sorted(c.weight for c in by_id.values()) == pytest.approx([0.5, 1.5], rel=1e-9)


# --- order and continuation -------------------------------------------------


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_candidates_come_in_ascending_key_then_id(session_factory, mixed_pool, seed):
    with session_factory() as session:
        candidates = _lane(session, seed=seed)

    pairs = [(float(c.key), c.post.id) for c in candidates]
    assert pairs == sorted(pairs)
    assert len(set(_ids(candidates))) == len(candidates)


def test_different_seeds_give_different_orders(session_factory, mixed_pool):
    with session_factory() as session:
        orders = {tuple(_ids(_lane(session, seed=seed))) for seed in range(1, 6)}

    assert len(orders) > 1


def test_the_same_seed_gives_the_same_order(session_factory, mixed_pool):
    with session_factory() as session:
        first = _ids(_lane(session, seed=11))
        second = _ids(_lane(session, seed=11))

    assert first == second


@pytest.mark.parametrize("split", [1, 4, 9, 14])
def test_after_continues_exactly_where_a_read_stopped(session_factory, mixed_pool, split):
    with session_factory() as session:
        whole = _ids(_lane(session, seed=5))
        head = _lane(session, seed=5, limit=split)
        last = head[-1]
        tail = _lane(session, seed=5, after=(last.key, last.post.id))

    assert len(head) == split
    assert _ids(head) + _ids(tail) == whole


#: The key as the sequence has written it since 2026-12-27 (ADR 0056). A cursor
#: holds this text, so another way to compute it may not change one digit.
_KEY_AS_CURSORS_HOLD_IT = text("""
    SELECT CAST(
        -ln((abs(CAST(hashtextextended(:prefix || CAST(id AS text), 0) AS float8)) + 1.0::float8)
            / 9223372036854775808::float8)
        / (
            (1.0::float8 + 1.0::float8 * ln(1.0::float8 + CAST(:likes AS float8))
                + 1.5::float8 * ln(1.0::float8 + CAST(:replies AS float8))
                + 1.5::float8 * ln(1.0::float8 + CAST(:reposts AS float8)))
            * greatest(0.1::float8, power(0.5::float8, age_hours / 72.0::float8))
            * CASE WHEN age_hours < 24.0::float8 THEN 1.5::float8 ELSE 1.0::float8 END
        ) AS text)
    FROM (
        SELECT id, greatest(0.0::float8,
            CAST(extract(epoch FROM CAST(:now AS timestamptz) - created_at) AS float8)
                / 3600.0::float8) AS age_hours
        FROM posts WHERE id = :id
    ) AS aged
""")

_MICROSECOND_HOURS = 1 / 3_600_000_000


def test_each_key_is_digit_for_digit_the_one_cursors_hold(session_factory, mixed_pool):
    """Around the two ages where the weight changes shape: the end of the
    fresh boost (24 hours) and the recency floor (72 x log2(10) hours)."""
    floor = 72 * math.log2(10)
    ages = [-5, 0, 0.123456, 24 - _MICROSECOND_HOURS, 24, 24 + _MICROSECOND_HOURS, 100.7]
    ages += [floor + shift for shift in (-1, -1e-6, 0, 1e-6, 0.5, 1 - 1e-6, 1, 1 + 1e-6, 2, 9000)]
    with session_factory() as session:
        author = _user(session, "aged_author")
        for age in ages:
            _post(session, author, hours_old=age)
        candidates = _lane(session, seed=17)
        expected = [
            session.scalar(
                _KEY_AS_CURSORS_HOLD_IT,
                {
                    "prefix": "17:",
                    "id": c.post.id,
                    "likes": c.likes,
                    "replies": c.replies,
                    "reposts": c.reposts,
                    "now": NOW,
                },
            )
            for c in candidates
        ]

    assert len(candidates) > len(ages)
    assert [c.key for c in candidates] == expected


def test_after_the_last_candidate_is_empty(session_factory, mixed_pool):
    with session_factory() as session:
        last = _lane(session, seed=5)[-1]

        assert _lane(session, seed=5, after=(last.key, last.post.id)) == []


def test_limit_caps_the_read(session_factory, mixed_pool):
    with session_factory() as session:
        assert len(_lane(session, limit=3)) == 3


# --- lanes ---------------------------------------------------------------------


def test_author_ids_restrict_the_lane_to_those_authors(session_factory, mixed_pool):
    first, second, _ = mixed_pool
    with session_factory() as session:
        candidates = _lane(session, author_ids={first, second})

    assert candidates
    assert {c.post.author_id for c in candidates} == {first, second}


def test_exclude_author_ids_remove_those_authors(session_factory, mixed_pool):
    first, second, third = mixed_pool
    with session_factory() as session:
        candidates = _lane(session, exclude_author_ids={first, second})

    assert candidates
    assert {c.post.author_id for c in candidates} == {third}


def test_the_two_lanes_partition_the_whole_pool(session_factory, mixed_pool):
    first, _, _ = mixed_pool
    with session_factory() as session:
        whole = set(_ids(_lane(session)))
        followed = set(_ids(_lane(session, author_ids={first})))
        other = set(_ids(_lane(session, exclude_author_ids={first})))

    assert followed and other
    assert followed | other == whole
    assert not followed & other


def test_lanes_read_together_are_the_lanes_read_alone(session_factory, mixed_pool):
    first, _, _ = mixed_pool
    with session_factory() as session:
        start = _lane(session, seed=9, exclude_author_ids={first})[1]
        after = (start.key, start.post.id)
        followed, nobody, other = query_feed_lanes(
            session,
            seed=9,
            lanes=[
                FeedLane(author_ids={first}),
                FeedLane(author_ids=set()),
                FeedLane(exclude_author_ids={first}, after=after),
            ],
            boosted_game_ids=None,
            weights=FEED_WEIGHTS,
            now=NOW,
            limit=3,
        )

        assert followed == _lane(session, seed=9, author_ids={first}, limit=3)
        assert nobody == []
        assert other == _lane(session, seed=9, exclude_author_ids={first}, after=after, limit=3)
    assert len(followed) == len(other) == 3


def test_a_liked_reply_that_is_also_a_blank_repost_is_admitted_by_its_own_like(
    session_factory,
):
    """Its counts are its original's; its place in the pool is its own."""
    with session_factory() as session:
        author = _user(session, "both_author")
        original = _post(session, author)
        _like(session, original, author)
        both = {"text": None, "is_reply": True, "is_repost": True}
        both |= {"parent_post_id": original.id, "original_post_id": original.id}
        liked, unliked = _post(session, author, **both), _post(session, author, **both)
        _like(session, liked, author)

        ids = _ids(_lane(session))

    assert liked.id in ids
    assert unliked.id not in ids


def test_an_empty_author_set_is_an_empty_lane(session_factory, mixed_pool):
    with session_factory() as session:
        assert _lane(session, author_ids=set()) == []


# --- visibility: exactly query_feed_posts' pool ---------------------------------


@pytest.fixture()
def visibility_world(session_factory):
    with session_factory() as session:
        author = _user(session, "vis_author")
        fan = _user(session, "vis_fan")
        gone = _user(session, "vis_gone")
        top = _post(session, author, text="top")
        liked_reply = _post(session, fan, text="liked", is_reply=True, parent_post_id=top.id)
        _like(session, liked_reply, author)
        unliked_reply = _post(session, fan, text="unliked", is_reply=True, parent_post_id=top.id)
        repost = _post(session, fan, text=None, is_repost=True, original_post_id=top.id)
        quote = _post(session, fan, text="quote", is_repost=True, original_post_id=top.id)
        owner_deleted = _post(session, author, text="deleted", deleted_at=NOW)
        by_gone = _post(session, gone, text="hidden with its author")
        gone.deleted_at = NOW
        session.commit()
        return {
            "top": top.id,
            "liked_reply": liked_reply.id,
            "unliked_reply": unliked_reply.id,
            "repost": repost.id,
            "quote": quote.id,
            "owner_deleted": owner_deleted.id,
            "by_gone": by_gone.id,
        }


def test_the_pool_is_exactly_query_feed_posts_selection(session_factory, visibility_world):
    with session_factory() as session:
        lane = set(_ids(_lane(session)))
        feed = {
            p.id
            for p in query_feed_posts(
                session, author_ids=None, mentioned_game_ids=None, before_id=None, limit=100
            )
        }

    assert lane == feed


@pytest.mark.parametrize("name", ["top", "liked_reply", "repost", "quote"])
def test_the_pool_admits(session_factory, visibility_world, name):
    with session_factory() as session:
        assert visibility_world[name] in _ids(_lane(session))


@pytest.mark.parametrize("name", ["unliked_reply", "owner_deleted", "by_gone"])
def test_the_pool_leaves_out(session_factory, visibility_world, name):
    with session_factory() as session:
        assert visibility_world[name] not in _ids(_lane(session))


# --- counts ----------------------------------------------------------------------


def _counts(session, post_id: int, **lane_args) -> tuple[int, int, int]:
    [candidate] = [c for c in _lane(session, **lane_args) if c.post.id == post_id]
    return candidate.likes, candidate.replies, candidate.reposts


def test_counts_are_likes_direct_replies_and_reposts(session_factory):
    with session_factory() as session:
        author = _user(session, "cnt_author")
        fans = [_user(session, f"cnt_fan_{n}") for n in range(3)]
        post = _post(session, author)
        _like(session, post, *fans)
        reply = _post(session, fans[0], text="r1", is_reply=True, parent_post_id=post.id)
        _post(session, fans[1], text="r2", is_reply=True, parent_post_id=post.id)
        # A reply to a reply is not a direct reply of `post`.
        _post(session, fans[2], text="rr", is_reply=True, parent_post_id=reply.id)
        _post(session, fans[0], text=None, is_repost=True, original_post_id=post.id)
        _post(session, fans[1], text="quote", is_repost=True, original_post_id=post.id)

        assert _counts(session, post.id) == (3, 2, 2)


def test_replies_and_reposts_by_soft_deleted_authors_are_not_counted(session_factory):
    with session_factory() as session:
        author = _user(session, "sd_author")
        fan = _user(session, "sd_fan")
        gone = _user(session, "sd_gone")
        post = _post(session, author)
        _post(session, fan, text="r", is_reply=True, parent_post_id=post.id)
        _post(session, gone, text="r", is_reply=True, parent_post_id=post.id)
        _post(session, fan, text=None, is_repost=True, original_post_id=post.id)
        _post(session, gone, text=None, is_repost=True, original_post_id=post.id)
        # An owner-deleted reply is not counted either, as reply_counts.
        _post(session, fan, text="r", is_reply=True, parent_post_id=post.id, deleted_at=NOW)
        gone.deleted_at = NOW
        session.commit()

        _, replies, reposts = _counts(session, post.id)

    assert (replies, reposts) == (1, 1)


def test_likes_are_counted_as_like_counts_counts_them(session_factory):
    """The weight follows the count the card shows: like_counts counts
    every like, a soft-deleted liker's included, and so does the pool."""
    with session_factory() as session:
        author = _user(session, "sdl_author")
        fan = _user(session, "sdl_fan")
        gone = _user(session, "sdl_gone")
        post = _post(session, author)
        _like(session, post, fan, gone)
        gone.deleted_at = NOW
        session.commit()

        likes, _, _ = _counts(session, post.id)

        assert likes == like_counts(session, [post.id])[post.id] == 2


def _repost_world(session) -> dict[str, int]:
    """An original with two likes, one reply and four reposts: a plain
    repost, a plain one with empty text, a quote repost with one like of its own,
    and a text-less repost carrying processed media (weighed as plain:
    the pool read has no SQL view of media, FEED-004)."""
    author = _user(session, "rp_author")
    fans = [_user(session, f"rp_fan_{n}") for n in range(3)]
    original = _post(session, author)
    _like(session, original, fans[0], fans[1])
    _post(session, fans[0], text="r", is_reply=True, parent_post_id=original.id)
    plain = _post(session, fans[0], text=None, is_repost=True, original_post_id=original.id)
    empty_text = _post(session, fans[2], text="", is_repost=True, original_post_id=original.id)
    quote = _post(session, fans[1], text="quote", is_repost=True, original_post_id=original.id)
    _like(session, quote, fans[2])
    with_media = _post(session, fans[2], text=None, is_repost=True, original_post_id=original.id)
    session.add(
        Media(
            uploader_id=fans[2].id,
            post_id=with_media.id,
            status=MediaStatus.PROCESSED,
            s3_key_public="pub.jpg",
        )
    )
    session.commit()
    return {
        "original": original.id,
        "plain": plain.id,
        "empty_text": empty_text.id,
        "quote": quote.id,
        "with_media": with_media.id,
    }


def test_a_plain_repost_carries_its_originals_counts(session_factory):
    with session_factory() as session:
        ids = _repost_world(session)

        original = _counts(session, ids["original"])
        assert original == (2, 1, 4)
        assert _counts(session, ids["plain"]) == original
        assert _counts(session, ids["empty_text"]) == original


def test_a_quote_repost_has_its_own_counts(session_factory):
    with session_factory() as session:
        ids = _repost_world(session)

        assert _counts(session, ids["quote"]) == (1, 0, 0)


# --- team_linked ---------------------------------------------------------------


@pytest.fixture()
def team_world(session_factory):
    """BOS is the boosted team: its two games are boosted_game_ids."""
    with session_factory() as session:
        bos, lal = add_team(session, "BOS"), add_team(session, "LAL")
        nyk, mia = add_team(session, "NYK"), add_team(session, "MIA")
        bos_game = add_game(session, home=bos, away=lal, when=date(2026, 1, 10), season="2025-26")
        other_game = add_game(session, home=nyk, away=mia, when=date(2026, 1, 11), season="2025-26")
        bos_player = add_player(session, "Bos", "Player")
        nyk_player = add_player(session, "Nyk", "Player")
        bos_line = add_line(session, game=bos_game, team=bos, player=bos_player)
        nyk_line = add_line(session, game=other_game, team=nyk, player=nyk_player)
        session.commit()
        author = _user(session, "team_author")

        mention = _post(session, author, text="mention")
        other_mention = _post(session, author, text="other mention")
        session.add_all(
            [
                EventMention(post_id=mention.id, game_id=bos_game.id, raw_token="#G"),
                EventMention(post_id=other_mention.id, game_id=other_game.id, raw_token="#G"),
            ]
        )
        session.commit()
        posts = {
            "mention": mention.id,
            "game_final": _post(session, author, linked_game_id=bos_game.id).id,
            "player_game": _post(
                session,
                author,
                linked_player_game_stats_id=bos_line.id,
                linked_line_game_id=bos_game.id,
            ).id,
            "other_mention": other_mention.id,
            "other_game_final": _post(session, author, linked_game_id=other_game.id).id,
            "other_player_game": _post(
                session,
                author,
                linked_player_game_stats_id=nyk_line.id,
                linked_line_game_id=other_game.id,
            ).id,
            "career": _post(
                session, author, linked_player_id=bos_player.id, linked_player_scope="regular"
            ).id,
            "plain": _post(session, author).id,
        }
        return bos_game.id, posts


@pytest.mark.parametrize(
    ("name", "linked"),
    [
        ("mention", True),
        ("game_final", True),
        ("player_game", True),
        ("other_mention", False),
        ("other_game_final", False),
        ("other_player_game", False),
        ("career", False),
        ("plain", False),
    ],
)
def test_team_linked_matches_query_feed_posts_game_relevance(
    session_factory, team_world, name, linked
):
    game_id, posts = team_world
    with session_factory() as session:
        by_id = {c.post.id: c for c in _lane(session, boosted_game_ids={game_id})}

    assert by_id[posts[name]].team_linked is linked


def test_no_boosted_games_links_nothing(session_factory, team_world):
    _, posts = team_world
    with session_factory() as session:
        candidates = _lane(session, boosted_game_ids=None)

    assert {c.post.id for c in candidates} == set(posts.values())
    assert not any(c.team_linked for c in candidates)


def test_a_post_with_a_link_and_a_mention_of_the_team_is_one_candidate(session_factory, team_world):
    game_id, posts = team_world
    with session_factory() as session:
        session.add(EventMention(post_id=posts["game_final"], game_id=game_id, raw_token="#G"))
        session.commit()
        ids = _ids(_lane(session, boosted_game_ids={game_id}))

    assert ids.count(posts["game_final"]) == 1


# --- statistics over many seeds ----------------------------------------------------
#
# A key -ln(u) / w is an exponential race: of two posts, one with weight a
# comes first with probability a / (a + b). Each contender below races its
# own plain twin (same author lane, same age, no counts, no team link):
#   20 likes, 48h:  (1 + ln 21) x 0.63 = 2.55 vs 0.63 -> first 80% of seeds
#   2h old:         0.98 x 1.5 = 1.47 vs 0.63         -> first 70%
#   team-linked:    0.63 x 1.5 = 0.94 vs 0.63         -> first 60%
# Over 1000 fixed seeds the weakest (60%, about 600 wins) clears 500 by six
# standard deviations. The seeds, ids and `now` are fixed, so the outcome is
# the same on every run: there is no threshold to flake.

SEEDS = range(1, 1001)


@pytest.fixture()
def contest_world(session_factory):
    with session_factory() as session:
        home, away = add_team(session, "CHA"), add_team(session, "CHB")
        game = add_game(session, home=home, away=away, when=date(2026, 1, 5), season="2025-26")
        session.commit()
        fans = [_user(session, f"contest_fan_{n}") for n in range(20)]
        contests = {}
        for name in ("liked", "fresh", "team"):
            author = _user(session, f"contest_{name}")
            twin = _post(session, author, hours_old=48.0)
            contender = _post(
                session,
                author,
                hours_old=2.0 if name == "fresh" else 48.0,
                linked_game_id=game.id if name == "team" else None,
            )
            if name == "liked":
                _like(session, contender, *fans)
            contests[name] = (author.id, contender.id, twin.id)
        return game.id, contests


@pytest.mark.parametrize("name", ["liked", "fresh", "team"])
def test_a_weightier_post_reaches_position_0_more_often_than_its_plain_twin(
    session_factory, contest_world, name
):
    game_id, contests = contest_world
    author_id, contender, twin = contests[name]
    wins = {contender: 0, twin: 0}
    with session_factory() as session:
        for seed in SEEDS:
            [first] = _lane(
                session,
                seed=seed,
                author_ids={author_id},
                boosted_game_ids={game_id},
                limit=1,
            )
            wins[first.post.id] += 1

    assert wins[contender] + wins[twin] == len(SEEDS)
    assert wins[contender] > wins[twin], wins

"""FEED-004 (ADR 0056 items 3, 4, 5, 14): the pure weight and slot rules.

`post_weight` is pinned against literal numbers worked out by hand from
w = (1 + ln(1+likes) + 1.5 ln(1+replies) + 1.5 ln(1+reposts)) x recency x team,
recency = max(0.1, 0.5^(age_hours/72)), x1.5 under 24 hours, team = 1.5 when
team-linked. The pool read in posts/ computes the same weight in SQL from
FEED_WEIGHTS (tests/posts/test_feed_pool.py checks the two agree).
"""

from __future__ import annotations

import pytest

from app.feed.weights import (
    DEFAULT_LIMIT,
    FEED_WEIGHTS,
    SEQUENCE_CAP,
    lane_for_position,
    post_weight,
)
from app.posts.service import FeedWeights


@pytest.mark.parametrize(
    ("likes", "replies", "reposts", "age_hours", "team_linked", "expected"),
    [
        # No engagement, brand new: base 1, recency 1 x fresh 1.5.
        (0, 0, 0, 0.0, False, 1.5),
        # One half-life old, past the fresh window.
        (0, 0, 0, 72.0, False, 0.5),
        # Exactly 24 hours: no fresh boost any more, 0.5^(1/3).
        (0, 0, 0, 24.0, False, 0.7937005259840998),
        # Just under 24 hours: the fresh boost still applies.
        (0, 0, 0, 23.99, False, 1.190665409343712),
        # 0.5^(240/72) = 0.0992 is under the 0.1 floor.
        (0, 0, 0, 240.0, False, 0.1),
        (0, 0, 0, 10000.0, False, 0.1),
        # 200 hours: 0.5^(200/72) = 0.1458, above the floor.
        (0, 0, 9, 200.0, False, 0.6494472006481322),
        # Every count: 1 + ln4 + 1.5 ln2 + 1.5 ln3 = 5.0739..., x0.5.
        (3, 1, 2, 72.0, False, 2.5369667824809867),
        # The same post linked to the viewer's team: x1.5.
        (3, 1, 2, 72.0, True, 3.8054501737214803),
        (10, 0, 0, 48.0, False, 2.140539889768475),
        # Fresh and team-linked multiply: (1 + 1.5 ln5) x 0.5^(1/6) x 1.5 x 1.5.
        (0, 4, 0, 12.0, True, 6.843752950075525),
        (0, 0, 0, 0.0, True, 2.25),
    ],
)
def test_post_weight_matches_the_adr_formula(
    likes: int, replies: int, reposts: int, age_hours: float, team_linked: bool, expected: float
) -> None:
    weight = post_weight(
        likes=likes,
        replies=replies,
        reposts=reposts,
        age_hours=age_hours,
        team_linked=team_linked,
    )

    assert weight == pytest.approx(expected, rel=1e-12)


def test_post_weight_grows_with_each_count() -> None:
    plain = post_weight(likes=0, replies=0, reposts=0, age_hours=48.0, team_linked=False)

    for counts in ({"likes": 1}, {"replies": 1}, {"reposts": 1}):
        kwargs = {"likes": 0, "replies": 0, "reposts": 0, **counts}
        assert post_weight(**kwargs, age_hours=48.0, team_linked=False) > plain, counts


@pytest.mark.parametrize(
    ("position", "lane"),
    [
        (0, "followed"),
        (1, "followed"),
        (2, "other"),
        (3, "followed"),
        (4, "followed"),
        (5, "other"),
        (6, "followed"),
        (7, "followed"),
        (8, "other"),
        (9, "followed"),
        (10, "followed"),
        (11, "other"),
        (98, "other"),
        (99, "followed"),
    ],
)
def test_lane_for_position_takes_other_on_every_third_slot(position: int, lane: str) -> None:
    assert lane_for_position(position) == lane


def test_twelve_positions_hold_eight_followed_slots() -> None:
    lanes = [lane_for_position(p) for p in range(12)]

    assert lanes.count("followed") == 8
    assert lanes.count("other") == 4


def test_every_batch_of_four_holds_two_or_three_followed_slots() -> None:
    for start in range(0, 100, 4):
        followed = [lane_for_position(p) for p in range(start, start + 4)].count("followed")
        assert followed in (2, 3), start


def test_sequence_cap_and_default_limit() -> None:
    assert SEQUENCE_CAP == 100
    assert DEFAULT_LIMIT == 4


def test_feed_weights_carry_the_adr_constants_to_posts() -> None:
    assert FEED_WEIGHTS == FeedWeights(
        like=1.0,
        reply=1.5,
        repost=1.5,
        half_life_hours=72.0,
        recency_floor=0.1,
        fresh_hours=24.0,
        fresh_boost=1.5,
        team_boost=1.5,
    )

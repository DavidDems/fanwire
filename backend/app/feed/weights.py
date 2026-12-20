"""The home feed's weights and slot pattern (ADR 0056 items 3, 4, 5, 9, 14).

Every constant of the weighted-random sequence lives here. The pool read in
posts/ computes the same weight in SQL from FEED_WEIGHTS, passed to it as an
argument (posts/ imports nothing from feed/); post_weight is that formula in
Python, for the tests that pin both.

    w = (1 + like ln(1+likes) + reply ln(1+replies) + repost ln(1+reposts))
        x recency x team
    recency = max(floor, 0.5^(age_hours / half_life)), x fresh_boost under
              fresh_hours
    team = team_boost when the post links one of the viewer's preferred
           team's games, else 1

A post newer than the sequence's clock (`now`, the cursor's minted_at) is
treated as age 0, in SQL and here alike.
"""

from __future__ import annotations

import math
from typing import Literal

from app.posts.service import FeedWeights

Lane = Literal["followed", "other"]

#: A sequence ends `capped` at this position: 25 batches of DEFAULT_LIMIT.
SEQUENCE_CAP = 100
DEFAULT_LIMIT = 4

FEED_WEIGHTS = FeedWeights(
    like=1.0,
    reply=1.5,
    repost=1.5,
    half_life_hours=72.0,
    recency_floor=0.1,
    fresh_hours=24.0,
    fresh_boost=1.5,
    team_boost=1.5,
)


def post_weight(
    *,
    likes: int,
    replies: int,
    reposts: int,
    age_hours: float,
    team_linked: bool,
    weights: FeedWeights = FEED_WEIGHTS,
) -> float:
    base = (
        1.0
        + weights.like * math.log1p(likes)
        + weights.reply * math.log1p(replies)
        + weights.repost * math.log1p(reposts)
    )
    age = max(0.0, age_hours)
    recency = max(weights.recency_floor, math.pow(0.5, age / weights.half_life_hours))
    if age < weights.fresh_hours:
        recency *= weights.fresh_boost
    team = weights.team_boost if team_linked else 1.0
    return base * recency * team


def lane_for_position(position: int) -> Lane:
    """Two followed slots, then one other: position p is `other` when
    p % 3 == 2. By global position, so batches of any size stay seamless."""
    return "other" if position % 3 == 2 else "followed"

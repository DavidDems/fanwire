"""The home feed's seeded weighted-random sequence (ADR 0056), one page at a
time.

Two lanes, each read from posts/ in ascending (key, id), both by one call of
app.posts.service.query_feed_lanes: `followed` (the viewer's active followed
ids plus the viewer) and `other` (everyone else). A guest, or a viewer who
follows nobody active, has only `other`. Position p takes the lane
app.feed.weights.lane_for_position names; a dry lane is refilled from the
other. A page reads both lanes in one statement, at most as many rows of each
as the page can take: a fixed number of statements per page, whatever its
size. A page that comes up short has emptied both lanes and ends the sequence
`exhausted`; a pool that is an exact multiple of the page size ends on one
empty page.

feed/ supplies what posts/ does not own: the followed ids
(app.users.service), the viewer's team's game ids (app.events.service), the
seed, the slot pattern and the cursor.
"""

from __future__ import annotations

import hashlib
import secrets
from collections import deque
from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy.orm import Session

from app.events.service import game_ids_for_team
from app.feed.cursor import HomeFeedCursor
from app.feed.weights import FEED_WEIGHTS, SEQUENCE_CAP, Lane, lane_for_position
from app.posts.models import Post
from app.posts.service import FeedCandidate, FeedLane, query_feed_lanes
from app.users.models import User
from app.users.service import active_followed_user_ids

EndReason = Literal["exhausted", "capped"]

#: A guest's followed set: never the digest of a viewer's.
GUEST_FOLLOWS_HASH = "0" * 16


@dataclass(frozen=True)
class HomeFeedBatch:
    posts: list[Post]
    next_cursor: HomeFeedCursor | None
    end: EndReason | None
    reset: bool


def follows_hash(viewer_id: int, followed_ids: Collection[int]) -> str:
    """A digest of the viewer and the sorted active ids they follow: a
    cursor minted under another followed set no longer matches."""
    material = ",".join(str(i) for i in [viewer_id, *sorted(followed_ids)])
    return hashlib.sha256(material.encode()).hexdigest()[:16]


def _mint(follows: str) -> HomeFeedCursor:
    return HomeFeedCursor(
        seed=secrets.randbits(63),
        minted_at=datetime.now(UTC),
        position=0,
        followed_after=None,
        other_after=None,
        follows_hash=follows,
    )


def home_feed_batch(
    session: Session, viewer: User | None, cursor: HomeFeedCursor | None, limit: int
) -> HomeFeedBatch:
    """The page at `cursor` (a fresh sequence when None), at most `limit`
    posts and never past SEQUENCE_CAP. A cursor minted under another
    followed set is answered with a fresh first page and `reset`."""
    followed: set[int] = set()
    current_hash = GUEST_FOLLOWS_HASH
    if viewer is not None:
        active = active_followed_user_ids(session, viewer.id)
        current_hash = follows_hash(viewer.id, active)
        if active:
            followed = {*active, viewer.id}

    reset = cursor is not None and cursor.follows_hash != current_hash
    if cursor is None or reset:
        cursor = _mint(current_hash)

    boosted_game_ids = (
        game_ids_for_team(session, viewer.preferred_team_id)
        if viewer is not None and viewer.preferred_team_id is not None
        else None
    )
    count = min(limit, SEQUENCE_CAP - cursor.position)

    lanes: dict[Lane, FeedLane] = {
        "other": FeedLane(exclude_author_ids=followed, after=cursor.other_after)
    }
    if followed:
        lanes["followed"] = FeedLane(author_ids=followed, after=cursor.followed_after)
    reads = query_feed_lanes(
        session,
        seed=cursor.seed,
        lanes=list(lanes.values()),
        boosted_game_ids=boosted_game_ids,
        weights=FEED_WEIGHTS,
        now=cursor.minted_at,
        limit=count,
    )
    candidates: dict[Lane, deque[FeedCandidate]] = {"followed": deque(), "other": deque()}
    candidates.update((lane, deque(read)) for lane, read in zip(lanes, reads, strict=True))
    last: dict[Lane, tuple[str, int] | None] = {
        "followed": cursor.followed_after,
        "other": cursor.other_after,
    }

    posts: list[Post] = []
    for position in range(cursor.position, cursor.position + count):
        lane = lane_for_position(position)
        if not candidates[lane]:
            lane = "other" if lane == "followed" else "followed"
            if not candidates[lane]:
                break
        candidate = candidates[lane].popleft()
        posts.append(candidate.post)
        last[lane] = (candidate.key, candidate.post.id)

    position = cursor.position + len(posts)
    end: EndReason | None = None
    if len(posts) < count:
        end = "exhausted"
    elif position >= SEQUENCE_CAP:
        end = "capped"
    next_cursor = (
        None
        if end is not None
        else HomeFeedCursor(
            seed=cursor.seed,
            minted_at=cursor.minted_at,
            position=position,
            followed_after=last["followed"],
            other_after=last["other"],
            follows_hash=cursor.follows_hash,
        )
    )
    return HomeFeedBatch(posts=posts, next_cursor=next_cursor, end=end, reset=reset)

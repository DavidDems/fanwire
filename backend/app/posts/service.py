"""Plain functions operating on an injected Session -- no service class, no
hidden session/state (KISS, wiki/CodeContext/Standards/design-principles.md,
matching app.users.service's exact style).

See wiki/CodeContext/Modules/0x03d-posts-reports.md "Report" and
0x03c-posts-likes-mentions.md "PostLike" for the report_post/like_post/
unlike_post behavior these implement.

Per wiki/CodeContext/Modules/0x00-architecture.md "Connection rule", this
module imports app.posts.models and app.eventbus, plus app.users.models.User
-- the same narrow, already-sanctioned cross-module read posts/models.py's
own docstring establishes (Post.author_id is a real FK target into
users.User) -- plus media/'s public read function
app.media.service.processed_media_for_posts (see the repost toggle below),
and nothing else cross-module.

query_feed_posts/query_feed_lanes/like_counts/liked_post_ids/reply_counts/
repost_counts/reposted_post_ids/posts_by_ids/mentioned_game_ids_by_post/
replies_to are
this module's public read interface for feed/ (a later unit, per
wiki/CodeContext/Modules/0x06-feed.md): feed/ owns no tables of its own, so
every Post-related read it needs is exposed here instead of feed/ querying
app.posts.models directly.

repost_post/unrepost_post (POSTS-001) are the one-click repost toggle. A
*plain* repost is `is_repost` with no text (null or empty) and no attached
media -- a share with no content of its own. Whether a repost carries media
is read through media/'s public read interface
(app.media.service.processed_media_for_posts; attached media is always
Processed, PublishPostFacade refuses anything else), never by querying
media/'s table. A new repost publishes through PublishPostFacade (the one
publish path); un-reposting is the first delete of a post, limited to the
caller's own plain reposts (wiki/CodeContext/Modules/0x03b-posts-actions.md).

delete_post (POSTS-004) is an owner's soft delete: it sets Post.deleted_at
and nothing else (the route then has media/ delete the image, ADR 0063), and
_visible() -- not deleted, author not deactivated -- is the one visibility rule every read here applies. The repost toggle's own
lookups (_repost_target, _plain_reposts_by) deliberately read rows
unfiltered, so un-reposting a deleted original still works. No new
interaction (like, unlike, repost, report, reply, quote) is accepted on a
deleted post. deleted_post_ids is how feed/ and notifications/ learn which
posts are deleted, never by reading the column themselves.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any, Literal

from sqlalchemy import (
    BigInteger,
    BindParameter,
    ColumnElement,
    DateTime,
    Double,
    Integer,
    Select,
    Text,
    and_,
    bindparam,
    case,
    cast,
    delete,
    false,
    func,
    literal,
    or_,
    select,
    tuple_,
    union_all,
    update,
)
from sqlalchemy.orm import Session, aliased

from app.eventbus import PostEventBus
from app.media.service import processed_media_for_posts
from app.posts.facade import CreatePostRequest, PostNotFoundError, PublishPostFacade
from app.posts.models import EventMention, Post, PostLike, Report
from app.posts.moderation import RateLimiter
from app.users.lifecycle import fence_users
from app.users.models import User

POST_REPORTED = "PostReported"
POST_LIKED = "PostLiked"

#: Only a post's first likes publish PostLiked (ADR 0055): a like ranked past this
#: puts nothing on the bus. notifications/ enforces its own cap
#: (LIKE_NOTIFICATION_LIMIT) because an unlike frees a rank; keep the two equal.
LIKE_EVENT_LIMIT = 10

HistoryTab = Literal["posts", "replies", "likes", "reposts"]


def query_history_posts(
    session: Session,
    *,
    user_id: int,
    tab: HistoryTab,
    before_id: int | None,
    before_liked_at: datetime | None,
    limit: int,
) -> list[tuple[Post, datetime | None]]:
    """Own activity, filtered before paging, through posts/' public read API.

    Likes read ix_post_likes_user_created_post in descending (time, id)
    order. The other tabs read ix_posts_author_id_id in descending id order,
    with their flag predicates applied before LIMIT. A caller supplies one
    extra row to detect the true last page without a count query.
    """
    if tab == "likes":
        stmt = (
            select(Post, PostLike.created_at)
            .join(PostLike, PostLike.post_id == Post.id)
            .where(PostLike.user_id == user_id, _visible())
        )
        if before_id is not None and before_liked_at is not None:
            stmt = stmt.where(
                tuple_(PostLike.created_at, PostLike.post_id) < (before_liked_at, before_id)
            )
        rows = session.execute(
            stmt.order_by(PostLike.created_at.desc(), PostLike.post_id.desc()).limit(limit)
        )
        return [(post, liked_at) for post, liked_at in rows]

    posts_stmt = select(Post).where(Post.author_id == user_id, _visible())
    if tab == "posts":
        posts_stmt = posts_stmt.where(Post.is_reply.is_(False), Post.is_repost.is_(False))
    elif tab == "replies":
        posts_stmt = posts_stmt.where(Post.is_reply.is_(True))
    else:
        posts_stmt = posts_stmt.where(Post.is_repost.is_(True))
    if before_id is not None:
        posts_stmt = posts_stmt.where(Post.id < before_id)
    posts = session.scalars(posts_stmt.order_by(Post.id.desc()).limit(limit))
    return [(post, None) for post in posts]


class NotPostOwnerError(ValueError):
    """Raised by delete_post when the caller is not the post's author."""


class PlainRepostDeleteError(ValueError):
    """Raised by delete_post for a plain repost: that is removed by
    unrepost_post (DELETE /posts/{original}/repost), a hard delete, never
    soft-deleted."""


class ReportRateLimitExceeded(Exception):
    """Raised by report_post when the reporter's rate limiter refuses a new
    report (POSTS-010); the route answers 429. Never raised for a repeat or
    an unknown post."""


class AlreadyLikedError(ValueError):
    """Raised by like_post when the (user_id, post_id) pair already
    exists."""


class NotLikedError(ValueError):
    """Raised by unlike_post when the (user_id, post_id) pair doesn't
    exist."""


class RepostInUseError(ValueError):
    """Raised by unrepost_post when one of the caller's plain reposts is
    itself replied to or reposted: removing it would mean re-parenting
    someone else's post, which un-reposting does not do."""


def report_post(
    session: Session,
    event_bus: PostEventBus,
    *,
    post_id: int,
    reporter_id: int,
    rate_limiter: RateLimiter,
) -> Report | None:
    """Idempotent per wiki/CodeContext/Modules/0x03d-posts-reports.md: a repeat
    (post_id, reporter_id) is a no-op returning None, not an error. On a
    genuinely new report: creates the Report row, sets Post.reported = True
    if it wasn't already (never unset once true), commits, and publishes
    PostReported -- published on every new (non-duplicate) Report row, not
    only the very first one for a post, since each new report is itself
    meaningful information even though the Post.reported flag only flips
    once. Raises PostNotFoundError if post_id doesn't resolve to an
    existing, undeleted Post.

    The reporter's rate limit (POSTS-010, `rate_limiter`, the real one being
    app.posts.moderation.ReportCountRateLimiter) is checked after the 404
    and the repeat check and before the insert: a repeat stays a no-op and
    an unknown post stays PostNotFoundError even at the limit, and a refusal
    raises ReportRateLimitExceeded having written and published nothing."""
    fence_users(session, [reporter_id])
    post = _undeleted_post(session, post_id)

    existing = session.scalar(
        select(Report).where(Report.post_id == post_id, Report.reporter_id == reporter_id)
    )
    if existing is not None:
        return None

    if not rate_limiter.is_allowed(reporter_id):
        raise ReportRateLimitExceeded("report rate limit exceeded")

    report = Report(post_id=post_id, reporter_id=reporter_id)
    session.add(report)
    if not post.reported:
        post.reported = True
    session.commit()

    event_bus.publish(POST_REPORTED, {"post_id": post_id, "reporter_id": reporter_id})
    return report


def like_post(session: Session, event_bus: PostEventBus, *, user_id: int, post_id: int) -> PostLike:
    """Same fail-fast-on-duplicate shape as app.users.service.follow():
    raises AlreadyLikedError (checked first, for a clearer error than a raw
    IntegrityError) if (user_id, post_id) already exists. Raises
    PostNotFoundError, first, for an unknown or deleted post.

    After the commit, publishes PostLiked when this like is among the post's
    first LIKE_EVENT_LIMIT, ranked by (created_at, user_id) among the likes
    that exist (so two simultaneous likes get distinct ranks). The author's
    notification is notifications/'s decision (ADR 0055), made from the event."""
    fence_users(session, [user_id])
    _undeleted_post(session, post_id)
    existing = session.scalar(
        select(PostLike).where(PostLike.user_id == user_id, PostLike.post_id == post_id)
    )
    if existing is not None:
        raise AlreadyLikedError(f"User {user_id!r} has already liked post {post_id!r}")

    row = PostLike(user_id=user_id, post_id=post_id)
    session.add(row)
    session.commit()

    rank = session.scalar(
        select(func.count())
        .select_from(PostLike)
        .where(
            PostLike.post_id == post_id,
            tuple_(PostLike.created_at, PostLike.user_id) <= (row.created_at, row.user_id),
        )
    )
    if rank is not None and rank <= LIKE_EVENT_LIMIT:
        event_bus.publish(POST_LIKED, {"post_id": post_id, "liker_user_id": user_id})
    return row


def unlike_post(session: Session, *, user_id: int, post_id: int) -> None:
    """Same shape as app.users.service.unfollow(): raises NotLikedError if
    the pair doesn't exist, else hard-deletes the PostLike row (no
    soft-delete on likes, same as Follow). Raises PostNotFoundError, first,
    for an unknown or deleted post: a deleted post's likes stay as they were."""
    fence_users(session, [user_id])
    _undeleted_post(session, post_id)
    row = session.scalar(
        select(PostLike).where(PostLike.user_id == user_id, PostLike.post_id == post_id)
    )
    if row is None:
        raise NotLikedError(f"User {user_id!r} has not liked post {post_id!r}")

    session.delete(row)
    session.commit()


def query_feed_posts(
    session: Session,
    *,
    author_ids: Collection[int] | None,
    mentioned_game_ids: Collection[int] | None,
    before_id: int | None,
    limit: int,
) -> list[Post]:
    """Top-level posts (`is_reply=False`; reposts included -- a repost row
    also has `is_reply=False`) and replies with at least one like
    (POSTS-009; any like, the author's own included, as like_counts counts
    them), newest first by id, `id < before_id` when given: a liked reply
    sits at its own id, so a like moves nothing. `mentioned_game_ids` are the games a post is relevant
    through (POSTS-006): a legacy EventMention of one, a game_final link to
    one (`linked_game_id`) or a player_game link to a line in one
    (`linked_line_game_id`); a player_career link never counts. They are
    OR'd with `author_ids`, never producing duplicates (the mention
    condition is expressed as a `Post.id.in_(...)` subquery, not a join,
    specifically to avoid row multiplication from a post with several
    EventMention rows). Both None means no filter at all (the guest feed:
    all posts). Only _visible() posts."""
    stmt = select(Post).where(_in_feed_pool())

    conditions: list[ColumnElement[bool]] = []
    if author_ids is not None:
        conditions.append(Post.author_id.in_(author_ids))
    if mentioned_game_ids is not None:
        conditions.extend(_relevant_to_games(mentioned_game_ids))
    if conditions:
        stmt = stmt.where(or_(*conditions))

    if before_id is not None:
        stmt = stmt.where(Post.id < before_id)

    stmt = stmt.order_by(Post.id.desc()).limit(limit)
    return list(session.scalars(stmt).all())


def _in_feed_pool() -> ColumnElement[bool]:
    """The feed's selection: top-level posts (reposts included) and replies
    with a like, only _visible() ones. A correlated EXISTS, probed per
    candidate row through ix_post_likes_post_id, so query_feed_posts'
    newest-first scan stops at its limit."""
    has_a_like = select(PostLike.post_id).where(PostLike.post_id == Post.id).exists()
    return and_(or_(Post.is_reply.is_(False), has_a_like), _visible())


def _relevant_to_games(
    game_ids: Collection[int] | BindParameter[Any],
) -> list[ColumnElement[bool]]:
    """A post is relevant to a game through a legacy EventMention, a
    game_final link or a player_game link to a line in it (POSTS-006); a
    player_career link never counts. The mention is an IN subquery, not a
    join, so a post with several mentions stays one row."""
    return [
        Post.id.in_(select(EventMention.post_id).where(EventMention.game_id.in_(game_ids))),
        Post.linked_game_id.in_(game_ids),
        Post.linked_line_game_id.in_(game_ids),
    ]


@dataclass(frozen=True)
class FeedWeights:
    """The home feed's weight constants (ADR 0056 items 4, 5), handed to
    query_feed_lanes by feed/, which owns their values (app.feed.weights):
    w = (1 + like ln(1+likes) + reply ln(1+replies) + repost ln(1+reposts))
    x max(recency_floor, 0.5^(age_hours / half_life_hours))
    x fresh_boost (under fresh_hours) x team_boost (team-linked)."""

    like: float
    reply: float
    repost: float
    half_life_hours: float
    recency_floor: float
    fresh_hours: float
    fresh_boost: float
    team_boost: float


@dataclass(frozen=True)
class FeedLane:
    """One lane to read: the pool's posts by `author_ids` and not by
    `exclude_author_ids` (None: no restriction), after the (key, id) `after`."""

    author_ids: Collection[int] | None = None
    exclude_author_ids: Collection[int] | None = None
    after: tuple[str, int] | None = None


@dataclass(frozen=True)
class FeedCandidate:
    """One post of a home-feed lane with what its place was computed from.
    `key` is Postgres' float8 text, the only form a continuation compares."""

    post: Post
    key: str
    weight: float
    likes: int
    replies: int
    reposts: int
    team_linked: bool


#: u = (|hash| + 1) / HASH_SCALE lies in (0, 1]: as float8, 2^63 + 1 is 2^63.
#: Exactly the hash's range: a larger scale keeps u below 1, which adds a
#: constant to every -ln(u) and so favours heavy posts beyond their weight.
_HASH_SCALE = 2.0**63


def _float8(value: Any) -> ColumnElement[float]:
    return cast(value, Double())


def _constant(value: float) -> ColumnElement[float]:
    return literal(value, Double())


#: An hour past the age where a post reaches the recency floor, so that
#: rounding cannot move a post across it.
_FLOOR_SLACK_HOURS = 1


def _recency_times(weights: FeedWeights, now: datetime) -> dict[str, datetime]:
    """_recency's parameters: its clock, and the two ages as timestamps."""
    times = {"now": now, "fresh_since": now - timedelta(hours=weights.fresh_hours)}
    if weights.recency_floor > 0:
        hours_to_floor = weights.half_life_hours * math.log2(1 / weights.recency_floor)
        times["at_floor_before"] = now - timedelta(hours=hours_to_floor + _FLOOR_SLACK_HOURS)
    return times


def _recency(weights: FeedWeights) -> ColumnElement[float]:
    """FeedWeights' recency factor, without the fresh boost. The exact age is
    numeric arithmetic, the dearest part of a weight, so it is computed only
    for posts still above the floor."""
    now = bindparam("now", type_=DateTime(timezone=True))
    age_hours = func.greatest(
        _constant(0.0), _float8(func.extract("epoch", now - Post.created_at)) / 3600.0
    )
    recency: ColumnElement[float] = func.greatest(
        _constant(weights.recency_floor),
        func.power(_constant(0.5), age_hours / _constant(weights.half_life_hours)),
    )
    if weights.recency_floor > 0:
        at_floor_before = bindparam("at_floor_before", type_=DateTime(timezone=True))
        recency = case(
            (Post.created_at < at_floor_before, _constant(weights.recency_floor)), else_=recency
        )
    return recency


def _ids_parameter(name: str) -> BindParameter[Any]:
    return bindparam(name, type_=BigInteger(), expanding=True)


@dataclass(frozen=True)
class _LaneShape:
    """Which of a FeedLane's conditions its SQL has; the values are parameters."""

    author_ids: bool
    exclude_author_ids: bool
    after: bool


@lru_cache(maxsize=32)
def _feed_lanes_statement(
    shapes: tuple[_LaneShape, ...], boosted: bool, weights: FeedWeights
) -> Select[Any]:
    """query_feed_lanes' statement. Kept once built: on a pool of 1,000
    posts, building it takes about as long as running it."""
    counted_id = case(
        (
            and_(
                Post.is_repost.is_(True),
                _has_no_text(),
                Post.original_post_id.is_not(None),
            ),
            Post.original_post_id,
        ),
        else_=Post.id,
    )
    # Grouped aggregates, hash-joined on counted_id: per-row LATERAL probes
    # were ~10x slower on a 20k-post pool.
    response = aliased(Post)
    likes = (
        select(PostLike.post_id.label("pid"), func.count().label("n"))
        .group_by(PostLike.post_id)
        .subquery("likes")
    )
    replies = (
        select(response.parent_post_id.label("pid"), func.count().label("n"))
        .where(response.is_reply.is_(True), _visible(response))
        .group_by(response.parent_post_id)
        .subquery("replies")
    )
    reposts = (
        select(response.original_post_id.label("pid"), func.count().label("n"))
        .where(response.is_repost.is_(True), _visible(response))
        .group_by(response.original_post_id)
        .subquery("reposts")
    )
    team_linked = (
        or_(*_relevant_to_games(_ids_parameter("boosted_game_ids"))) if boosted else false()
    )
    hashed = func.hashtextextended(
        bindparam("seed_prefix", type_=Text()) + cast(Post.id, Text()), 0
    )
    u = (func.abs(_float8(hashed)) + 1.0) / _constant(_HASH_SCALE)

    counted = (
        select(
            Post.id.label("id"),
            Post.author_id.label("author_id"),
            func.coalesce(likes.c.n, 0).label("likes"),
            func.coalesce(replies.c.n, 0).label("replies"),
            func.coalesce(reposts.c.n, 0).label("reposts"),
            team_linked.label("team_linked"),
            _recency(weights).label("recency"),
            (Post.created_at > bindparam("fresh_since", type_=DateTime(timezone=True))).label(
                "fresh"
            ),
            (-func.ln(u)).label("unweighted_key"),
        )
        .select_from(Post)
        .outerjoin(likes, likes.c.pid == counted_id)
        .outerjoin(replies, replies.c.pid == counted_id)
        .outerjoin(reposts, reposts.c.pid == counted_id)
        .where(_in_feed_pool())
        .subquery("counted")
    )
    # The order of these factors is part of the cursor's contract: another one
    # can change a key's last digit, and an open sequence would skip a post.
    weight = (
        (
            1.0
            + _constant(weights.like) * func.ln(1.0 + _float8(counted.c.likes))
            + _constant(weights.reply) * func.ln(1.0 + _float8(counted.c.replies))
            + _constant(weights.repost) * func.ln(1.0 + _float8(counted.c.reposts))
        )
        * counted.c.recency
        * case((counted.c.fresh, _constant(weights.fresh_boost)), else_=1.0)
        * case((counted.c.team_linked, _constant(weights.team_boost)), else_=1.0)
    )
    weighted = (
        select(counted, weight.label("weight"))
        .cte("weighted")
        .prefix_with("MATERIALIZED", dialect="postgresql")
    )

    def read(index: int, shape: _LaneShape) -> Select[Any]:
        key = weighted.c.unweighted_key / weighted.c.weight
        stmt = select(literal(index).label("lane"), weighted, key.label("key"))
        if shape.author_ids:
            stmt = stmt.where(weighted.c.author_id.in_(_ids_parameter(f"author_ids_{index}")))
        if shape.exclude_author_ids:
            stmt = stmt.where(
                weighted.c.author_id.not_in(_ids_parameter(f"exclude_author_ids_{index}"))
            )
        if shape.after:
            after_key = bindparam(f"after_key_{index}", type_=Text())
            after_id = bindparam(f"after_id_{index}", type_=BigInteger())
            stmt = stmt.where(tuple_(key, weighted.c.id) > tuple_(_float8(after_key), after_id))
        return stmt.order_by(key, weighted.c.id).limit(bindparam("lane_limit", type_=Integer()))

    keyed = union_all(*(read(index, shape) for index, shape in enumerate(shapes))).subquery("keyed")
    return (
        select(
            keyed.c.lane,
            Post,
            cast(keyed.c.key, Text()),
            keyed.c.weight,
            keyed.c.likes,
            keyed.c.replies,
            keyed.c.reposts,
            keyed.c.team_linked,
        )
        .join(keyed, keyed.c.id == Post.id)
        .order_by(keyed.c.lane, keyed.c.key, keyed.c.id)
    )


def query_feed_lanes(
    session: Session,
    *,
    seed: int,
    lanes: Sequence[FeedLane],
    boosted_game_ids: Collection[int] | None,
    weights: FeedWeights,
    now: datetime,
    limit: int,
) -> list[list[FeedCandidate]]:
    """Lanes of the home feed's seeded weighted-random sequence (ADR 0056):
    for each of `lanes`, query_feed_posts' pool restricted as the lane says,
    in ascending (key, id) after its `after`, at most `limit` rows.

    key = -ln(u) / w, u = (|hashtextextended(seed || ':' || id, 0)| + 1)
    / 2^63 (cast to float8 before abs: abs of the minimum bigint
    overflows), w FeedWeights' formula at `now`. Counts: every like, as
    like_counts; direct replies and reposts (plain and quote), only
    _visible() ones, as reply_counts and repost_counts. A text-less repost
    is weighed by its original's counts (media is not consulted: posts/ has
    no SQL view of media/). team_linked: relevant to one of
    `boosted_game_ids`, as query_feed_posts' mentioned_game_ids matches.

    The key leaves SQL as text and `after`'s key is cast back to float8 in
    SQL, so a continuation compares exactly what the previous read ranked
    by.

    One statement, however many lanes: the pool is weighed once, in a
    materialized CTE of narrow rows, and each lane sorts its part of it. The
    counts are grouped aggregates hash-joined to the pool, one pass over each
    table; the posts themselves are fetched only for the rows returned."""
    parameters: dict[str, Any] = {
        "seed_prefix": f"{seed}:",
        "lane_limit": limit,
        **_recency_times(weights, now),
    }
    if boosted_game_ids:
        parameters["boosted_game_ids"] = list(boosted_game_ids)
    shapes = []
    for index, lane in enumerate(lanes):
        if lane.author_ids is not None:
            parameters[f"author_ids_{index}"] = list(lane.author_ids)
        if lane.exclude_author_ids:
            parameters[f"exclude_author_ids_{index}"] = list(lane.exclude_author_ids)
        if lane.after is not None:
            parameters[f"after_key_{index}"], parameters[f"after_id_{index}"] = lane.after
        shapes.append(
            _LaneShape(
                author_ids=lane.author_ids is not None,
                exclude_author_ids=bool(lane.exclude_author_ids),
                after=lane.after is not None,
            )
        )
    statement = _feed_lanes_statement(tuple(shapes), bool(boosted_game_ids), weights)
    rows = session.execute(statement, parameters).all()
    read_lanes: list[list[FeedCandidate]] = [[] for _ in lanes]
    for index, post, key, weight_value, like_count, reply_count, repost_count, linked in rows:
        read_lanes[index].append(
            FeedCandidate(
                post=post,
                key=key,
                weight=weight_value,
                likes=like_count,
                replies=reply_count,
                reposts=repost_count,
                team_linked=bool(linked),
            )
        )
    return read_lanes


def like_counts(session: Session, post_ids: Collection[int]) -> dict[int, int]:
    """Batch like-count lookup, keyed by post id. A post with zero likes is
    absent from the result entirely (callers use `.get(post_id, 0)`), same
    "absent means zero/none" shape as mentioned_game_ids_by_post."""
    if not post_ids:
        return {}

    rows = session.execute(
        select(PostLike.post_id, func.count())
        .where(PostLike.post_id.in_(post_ids))
        .group_by(PostLike.post_id)
    ).all()
    return {post_id: count for post_id, count in rows}


def liked_post_ids(session: Session, user_id: int, post_ids: Collection[int]) -> set[int]:
    """Which of `post_ids` has `user_id` liked -- for feed/'s
    `liked_by_viewer` field, one query per page rather than one per post."""
    if not post_ids:
        return set()

    return set(
        session.scalars(
            select(PostLike.post_id).where(
                PostLike.user_id == user_id, PostLike.post_id.in_(post_ids)
            )
        ).all()
    )


def mentioned_game_ids_by_post(session: Session, post_ids: Collection[int]) -> dict[int, list[int]]:
    """Batch EventMention lookup, keyed by post id. A post with no mentions
    is absent from the result entirely."""
    if not post_ids:
        return {}

    rows = session.execute(
        select(EventMention.post_id, EventMention.game_id).where(EventMention.post_id.in_(post_ids))
    ).all()
    result: dict[int, list[int]] = {}
    for post_id, game_id in rows:
        result.setdefault(post_id, []).append(game_id)
    return result


def search_posts(session: Session, query: str, *, limit: int, offset: int) -> list[Post]:
    """Full-text search over Post.search_vector (post text), per
    wiki/CodeContext/Modules/0x07-search.md. Queried with
    websearch_to_tsquery('english', :q) -- func.websearch_to_tsquery(...)
    below passes `query` as a bind parameter, never interpolated into SQL
    text, and websearch_to_tsquery itself tolerates arbitrary user input
    (quotes, operators, etc.) without raising. Replies are included (no
    is_reply filter); only _visible() posts. Ordered by rank desc, then
    newest first."""
    tsquery = func.websearch_to_tsquery("english", query)
    stmt = (
        select(Post)
        .where(_visible())
        .where(Post.search_vector.op("@@")(tsquery))
        .order_by(func.ts_rank(Post.search_vector, tsquery).desc(), Post.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(session.scalars(stmt).all())


def replies_to(session: Session, post_id: int) -> list[Post]:
    """Direct replies only, oldest first (natural thread reading order),
    only _visible() ones -- the thread's and GET /posts/{id}/replies' read
    alike."""
    stmt = (
        select(Post)
        .where(Post.parent_post_id == post_id, _visible())
        .order_by(Post.created_at.asc())
    )
    return list(session.scalars(stmt).all())


def _live_author(post: Any = Post) -> ColumnElement[bool]:
    """`post.author_id` names a user who is not soft-deleted, as an
    `IN (subquery)` so the GROUP BY counts below need no join. `post` is
    Post or an alias of it."""
    return post.author_id.in_(select(User.id).where(User.deleted_at.is_(None)))  # type: ignore[no-any-return]


def _visible(post: Any = Post) -> ColumnElement[bool]:
    """The one visibility rule every read applies: the owner has not
    deleted the post and its author is not deactivated. Recovering an
    account lifts only the second half, so a deleted post stays gone.
    `post` is Post or an alias of it (query_feed_lanes' counts)."""
    return and_(post.deleted_at.is_(None), _live_author(post))


def visible_post(session: Session, post_id: int) -> Post | None:
    """One post by id under _visible() -- GET /posts/{id}'s read."""
    return session.scalar(select(Post).where(Post.id == post_id, _visible()))


def _undeleted_post(session: Session, post_id: int) -> Post:
    """The post a new interaction names; PostNotFoundError for an unknown
    or deleted one. Only the owner's delete counts here: interacting with a
    deactivated author's post is unchanged."""
    post = session.get(Post, post_id)
    if post is None or post.deleted_at is not None:
        raise PostNotFoundError(f"No Post with id={post_id!r}")
    return post


def deleted_post_ids(session: Session, post_ids: Collection[int]) -> set[int]:
    """Which of `post_ids` their owner has deleted, one query -- for feed/'s
    `reposted_post_deleted` and notifications/' list. An unknown id is
    simply absent."""
    if not post_ids:
        return set()

    return set(
        session.scalars(
            select(Post.id).where(Post.id.in_(post_ids), Post.deleted_at.is_not(None))
        ).all()
    )


def existing_post_ids(session: Session, post_ids: Collection[int]) -> set[int]:
    """Which of `post_ids` still have a row, soft-deleted ones included, one
    query -- for notifications/' list, to tell an undone repost (unrepost_post
    hard-deletes the row, so deleted_post_ids can't see it). An unknown id is
    simply absent."""
    if not post_ids:
        return set()

    return set(session.scalars(select(Post.id).where(Post.id.in_(post_ids))).all())


def _has_no_text() -> ColumnElement[bool]:
    return or_(Post.text.is_(None), Post.text == "")


def reply_counts(session: Session, post_ids: Collection[int]) -> dict[int, int]:
    """Direct replies per post, only _visible() ones, so the count matches
    the thread replies_to shows. Absent means zero, as like_counts."""
    if not post_ids:
        return {}

    rows = session.execute(
        select(Post.parent_post_id, func.count())
        .where(Post.parent_post_id.in_(post_ids), Post.is_reply.is_(True), _visible())
        .group_by(Post.parent_post_id)
    ).all()
    # The IN filter already excludes NULL; the guard narrows the nullable FK for mypy.
    return {post_id: count for post_id, count in rows if post_id is not None}


def repost_counts(session: Session, post_ids: Collection[int]) -> dict[int, int]:
    """Reposts per post, plain and quote alike, only _visible() ones.
    Absent means zero, as like_counts."""
    if not post_ids:
        return {}

    rows = session.execute(
        select(Post.original_post_id, func.count())
        .where(Post.original_post_id.in_(post_ids), Post.is_repost.is_(True), _visible())
        .group_by(Post.original_post_id)
    ).all()
    # The IN filter already excludes NULL; the guard narrows the nullable FK for mypy.
    return {post_id: count for post_id, count in rows if post_id is not None}


def _without_media(session: Session, posts: list[Post]) -> list[Post]:
    """Drops the posts that carry attached media (one batched lookup
    through media/'s read interface): a text-less repost with an image has
    content of its own, so it is not a plain repost."""
    if not posts:
        return []
    with_media = processed_media_for_posts(session, [post.id for post in posts])
    return [post for post in posts if post.id not in with_media]


def _plain_reposts_by(session: Session, user_id: int, original_id: int) -> list[Post]:
    """`user_id`'s plain reposts of `original_id`, oldest first. /compose
    never prevented duplicates, so there can be more than one. Not under
    _visible(): un-reposting a deleted original must still find them."""
    candidates = session.scalars(
        select(Post)
        .where(
            Post.author_id == user_id,
            Post.is_repost.is_(True),
            Post.original_post_id == original_id,
            _has_no_text(),
        )
        .order_by(Post.id)
    ).all()
    return _without_media(session, list(candidates))


def reposted_post_ids(session: Session, user_id: int, post_ids: Collection[int]) -> set[int]:
    """Which of `post_ids` `user_id` has a *plain* repost of (a quote
    repost doesn't count) -- for feed/'s `reposted_by_viewer`, one query
    per page plus one media lookup for what it finds."""
    if not post_ids:
        return set()

    candidates = session.scalars(
        select(Post).where(
            Post.author_id == user_id,
            Post.is_repost.is_(True),
            Post.original_post_id.in_(post_ids),
            _has_no_text(),
        )
    ).all()
    return {
        post.original_post_id
        for post in _without_media(session, list(candidates))
        if post.original_post_id is not None
    }


def posts_by_ids(session: Session, post_ids: Collection[int]) -> dict[int, Post]:
    """Batch Post lookup keyed by id, only _visible() posts -- for feed/'s
    `reposted_post` and `replied_post`, one query for a page's originals
    and parents (deleted_post_ids tells a deleted one from one hidden by its
    author)."""
    if not post_ids:
        return {}

    rows = session.scalars(select(Post).where(Post.id.in_(post_ids), _visible())).all()
    return {post.id: post for post in rows}


def _is_plain_repost(session: Session, post: Post) -> bool:
    return bool(post.is_repost and not post.text and _without_media(session, [post]))


def _repost_target(session: Session, post_id: int) -> Post | None:
    """What a repost of `post_id` points at: the post itself, or, for a
    plain repost, what it reposts -- so a new repost never points at a plain
    repost. Loops because rows made through /compose may already chain
    plain reposts; an original always has a smaller id, so it ends. Reads
    rows whether deleted or not, so unrepost_post resolves a deleted
    original exactly as repost_post resolved it while it was live."""
    post = session.get(Post, post_id)
    while (
        post is not None and post.original_post_id is not None and _is_plain_repost(session, post)
    ):
        post = session.get(Post, post.original_post_id)
    return post


def _lock_reposts(session: Session, *, user_id: int, original_id: int) -> None:
    """Transaction-scoped advisory lock on (user, post), taken before the
    existence check: serializes "does the caller already have a plain
    repost? if not, publish one" (and the un-repost) for one pair, without
    a unique index -- existing data may already hold duplicates, which a
    unique index would refuse. Released by whichever commit or rollback
    ends the transaction. The key is a 64-bit hash of the pair; a collision
    only makes two unrelated pairs wait for each other."""
    key = f"posts.repost:{user_id}:{original_id}"
    session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(key, 0))))


def repost_post(
    session: Session, facade: PublishPostFacade, *, user_id: int, post_id: int
) -> tuple[Post, bool]:
    """Idempotent plain repost: returns (the repost, whether it was created
    by this call). Reposting a plain repost reposts its original; a quote
    repost is reposted as itself. Raises PostNotFoundError for an unknown
    post, or when what it resolves to is deleted. A new repost goes through
    PublishPostFacade.publish, so moderation, the commit and PostCreated
    behave exactly as for POST /posts; the facade's own exceptions
    propagate unchanged."""
    target = _repost_target(session, post_id)
    if target is None or target.deleted_at is not None:
        raise PostNotFoundError(f"No Post with id={post_id!r}")
    target_id = target.id
    # Gather every authority before the first lock. Locking just the actor
    # here would invert the facade's order for reciprocal reposts.
    owners = [user_id]
    if target.author_id is not None:
        owners.append(target.author_id)
    fence_users(session, owners)

    _lock_reposts(session, user_id=user_id, original_id=target_id)
    existing = _plain_reposts_by(session, user_id, target_id)
    if existing:
        session.commit()  # ends the transaction, releasing the lock
        return existing[0], False

    try:
        post = facade.publish(
            CreatePostRequest(author_id=user_id, is_repost=True, original_post_id=target_id)
        )
    except Exception:
        session.rollback()  # releases the lock before the error propagates
        raise
    return post, True


def unrepost_post(session: Session, *, user_id: int, post_id: int) -> None:
    """Removes every plain repost `user_id` has of `post_id` (resolved as
    repost_post resolves it, so the toggle is symmetric), together with the
    PostLike, Report and EventMention rows that reference them, in one
    transaction. Nothing to remove, or an unknown post, is not an error.
    Never touches a quote repost, a repost carrying media, or another
    user's repost. Raises RepostInUseError, removing nothing, when one of
    them is replied to or reposted."""
    fence_users(session, [user_id])
    target = _repost_target(session, post_id)
    if target is None:
        session.rollback()
        return
    target_id = target.id

    _lock_reposts(session, user_id=user_id, original_id=target_id)
    ids = [post.id for post in _plain_reposts_by(session, user_id, target_id)]
    if not ids:
        session.commit()
        return

    in_use = session.scalar(
        select(Post.id)
        .where(or_(Post.parent_post_id.in_(ids), Post.original_post_id.in_(ids)))
        .limit(1)
    )
    if in_use is not None:
        session.rollback()
        raise RepostInUseError(
            "A repost to remove has a reply or a repost of its own; nothing was removed"
        )

    session.execute(delete(PostLike).where(PostLike.post_id.in_(ids)))
    session.execute(delete(Report).where(Report.post_id.in_(ids)))
    session.execute(delete(EventMention).where(EventMention.post_id.in_(ids)))
    session.execute(delete(Post).where(Post.id.in_(ids)))
    session.commit()


def delete_post(session: Session, *, user_id: int, post_id: int) -> None:
    """The owner's soft delete (POSTS-004): sets Post.deleted_at and nothing
    else -- likes, reports, mentions, replies and reposts all stay. The image
    is the route's next step (app.media.service.remove_deleted_post_media).
    Idempotent: a repeat keeps the first timestamp. Raises
    PostNotFoundError for an unknown post, NotPostOwnerError when `user_id`
    is not its author, and PlainRepostDeleteError for a plain repost (that
    is unrepost_post's hard delete)."""
    fence_users(session, [user_id])
    post = session.get(Post, post_id)
    if post is None:
        raise PostNotFoundError(f"No Post with id={post_id!r}")
    if post.author_id != user_id:
        raise NotPostOwnerError(f"User {user_id!r} is not the author of post {post_id!r}")
    if _is_plain_repost(session, post):
        raise PlainRepostDeleteError(
            "A plain repost is removed with DELETE /posts/{original}/repost, not deleted"
        )

    if post.deleted_at is None:
        post.deleted_at = datetime.now(UTC)
        session.commit()


def account_post_ids(session: Session, user_id: int) -> list[int]:
    return list(
        session.scalars(
            select(Post.id).where(Post.author_id == user_id).order_by(Post.id).with_for_update()
        )
    )


def remove_account_posts(session: Session, user_id: int, post_ids: Collection[int]) -> None:
    """Keep only the owned ancestor closure needed by other authors' rows.

    Recursive UNION (not UNION ALL) terminates even on a malformed cyclic graph.
    Both reply and repost edges participate in the same closure. One DELETE
    handles the remaining self-referencing rows as a set, without leaf loops.
    """
    session.execute(
        delete(PostLike).where(
            or_(
                PostLike.user_id == user_id,
                PostLike.post_id.in_(post_ids),
            )
        )
    )
    session.execute(
        delete(Report).where(
            or_(
                Report.reporter_id == user_id,
                Report.post_id.in_(post_ids),
            )
        )
    )
    session.execute(delete(EventMention).where(EventMention.post_id.in_(post_ids)))
    if not post_ids:
        return
    child = Post.__table__.alias("dependent")
    ancestor = Post.__table__.alias("ancestor")
    retained = (
        select(ancestor.c.id, ancestor.c.parent_post_id, ancestor.c.original_post_id)
        .where(
            ancestor.c.author_id == user_id,
            or_(ancestor.c.id == child.c.parent_post_id, ancestor.c.id == child.c.original_post_id),
            or_(child.c.author_id != user_id, child.c.author_id.is_(None)),
        )
        .cte("retained_account_posts", recursive=True)
    )
    retained = retained.union(
        select(
            ancestor.c.id,
            ancestor.c.parent_post_id,
            ancestor.c.original_post_id,
        )
        .join(
            retained,
            or_(
                ancestor.c.id == retained.c.parent_post_id,
                ancestor.c.id == retained.c.original_post_id,
            ),
        )
        .where(ancestor.c.author_id == user_id)
    )
    retained_ids = list(session.scalars(select(retained.c.id)))
    session.execute(
        update(Post)
        .where(Post.id.in_(retained_ids))
        .values(
            author_id=None,
            text=None,
            deleted_at=func.coalesce(Post.deleted_at, func.now()),
            linked_game_id=None,
            linked_player_game_stats_id=None,
            linked_player_id=None,
            linked_player_scope=None,
            linked_line_game_id=None,
            linked_pick_id=None,
        )
    )
    session.execute(delete(Post).where(Post.id.in_(post_ids), Post.id.not_in(retained_ids)))

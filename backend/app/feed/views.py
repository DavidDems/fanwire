"""assemble_post_views -- the shared view-assembly function feed/'s routes
call, and that search/ (a later unit, per this unit's task brief) is
expected to reuse as-is. Kept public and module-level for exactly that
reason: it is a cross-module contract, not a private helper.

Batches every cross-module read into one call per read function per page
(no N+1): app.users.service.get_public_profiles, app.posts.service.
posts_by_ids/like_counts/liked_post_ids/reply_counts/repost_counts/
reposted_post_ids/mentioned_game_ids_by_post,
app.media.service.processed_media_for_posts. feed/ owns no tables of its
own (0x00-architecture.md Connection rule) -- every field below is
assembled from those modules' public read interfaces, never a direct query
against their tables.

A repost's `reposted_post` (POSTS-001) is built in the same pass: the
page's reposted originals are fetched in one query, added to the set every
batched read runs over, and their views built alongside the page's own --
one level deep, never recursing, so a page of 20 costs the same number of
statements as a page of 2. Which of those originals their owner deleted
(POSTS-004's `reposted_post_deleted`) is one more batched read,
app.posts.service.deleted_post_ids, in the same pass.

A reply's `replied_post` (POSTS-009) mirrors it: the page's parents join the
originals in that one posts_by_ids read and the same batch set. A parent
that is a plain repost stands for its original, as the post card shows it,
so the originals behind text-less repost parents are one more posts_by_ids
read, skipped when they are all already in the set; whether such a parent
carries media (and so is a quote, not a plain repost) comes from the same
batched media read. deleted_post_ids covers parents and those originals too.

A post's sports-data attachment (POSTS-006) is carried as `data_link`, read
from the Post row itself, and `data_link_preview`, assembled from events/'
batch reads: the links of every post in the pass, reposted originals
included, are gathered into three key sets, and app.events.service's
game_final_previews, player_game_previews and player_career_previews are
each called once, and not at all when their set is empty. So links cost a
fixed number of statements whatever the page size, and a page without
links reads no events/ table. A pick link (POSTS-011) is previewed the same
way, by one app.predictions.service.pick_previews call per pass, skipped
when the pass has no pick link; its status is read live, so a shared pick
shows its settlement with no change to the post.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Collection, Sequence
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.events.service import (
    game_final_previews,
    player_career_previews,
    player_game_previews,
)
from app.media.service import processed_media_for_posts
from app.posts.data_link import DataLink
from app.posts.models import Post
from app.posts.schemas import DataLinkOut
from app.posts.service import (
    deleted_post_ids,
    like_counts,
    liked_post_ids,
    mentioned_game_ids_by_post,
    posts_by_ids,
    reply_counts,
    repost_counts,
    reposted_post_ids,
)
from app.predictions.service import pick_previews
from app.users.schemas import AvatarInnerColor, AvatarOuterColor
from app.users.service import get_public_profiles


class AuthorView(BaseModel):
    id: int
    username: str
    profile_picture_media_id: int | None
    avatar_inner_color: AvatarInnerColor | None = None
    avatar_outer_color: AvatarOuterColor | None = None
    profile_picture_key: str | None = None


class MediaItemView(BaseModel):
    id: int
    s3_key_public: str | None
    s3_key_thumbnail: str | None


class TeamRefView(BaseModel):
    id: int
    name: str
    abbreviation: str


class GameFinalPreviewView(BaseModel):
    """A game_final link's preview: every field of
    app.events.service.GameFinalPreview."""

    type: Literal["game_final"]
    game_id: int
    date: datetime
    season: str
    game_type: str | None
    label: str | None
    sub_label: str | None
    series_game_number: int | None
    home_team: TeamRefView
    away_team: TeamRefView
    home_score: int
    away_score: int
    home_line_score: list[int] | None
    away_line_score: list[int] | None


class PlayerGamePreviewView(BaseModel):
    """A player_game link's preview: every field of
    app.events.service.PlayerGamePreview. A DNP line is as stored (null
    seconds_played, its dnp_reason, zeros)."""

    type: Literal["player_game"]
    line_id: int
    game_id: int
    player_id: int
    first_name: str | None
    last_name: str | None
    team: TeamRefView
    opponent: TeamRefView
    is_home: bool
    team_score: int
    opponent_score: int
    date: datetime
    season: str
    game_type: str | None
    label: str | None
    starter: bool
    seconds_played: int | None
    points: int
    rebounds: int
    assists: int
    steals: int
    blocks: int
    turnovers: int
    field_goals_made: int
    field_goals_attempted: int
    field_goal_pct: float | None
    three_pointers_made: int
    three_pointers_attempted: int
    three_point_pct: float | None
    free_throws_made: int
    free_throws_attempted: int
    free_throw_pct: float | None
    plus_minus: int | None
    dnp_reason: str | None


class PlayerCareerPreviewView(BaseModel):
    """A player_career link's preview: every field of
    app.events.service.PlayerCareerPreview, computed at read time, not a
    snapshot from the post's creation; a scope with no games has null
    averages."""

    type: Literal["player_career"]
    player_id: int
    first_name: str | None
    last_name: str | None
    position: str | None
    first_season: str | None
    last_season: str | None
    scope: str
    games_played: int
    points_per_game: float | None
    rebounds_per_game: float | None
    assists_per_game: float | None
    minutes_per_game: float | None
    field_goal_pct: float | None
    three_point_pct: float | None
    free_throw_pct: float | None


class PickPreviewView(BaseModel):
    """A pick link's preview: every field of
    app.predictions.service.PickPreview, read live (its status follows
    settlement); a team is null when events/ knows none for the game."""

    type: Literal["pick"]
    pick_id: int
    user_id: int
    nba_game_id: int
    season: str
    game_date: date
    picked_side: str
    picked_team_id: int
    home_team: TeamRefView | None
    away_team: TeamRefView | None
    points_if_correct: int
    status: str


DataLinkPreview = Annotated[
    GameFinalPreviewView | PlayerGamePreviewView | PlayerCareerPreviewView | PickPreviewView,
    Field(discriminator="type"),
]


class PostView(BaseModel):
    """feed/'s (and, per this unit's brief, search/'s) response shape for a
    single post. Deliberately its own schema, not app.posts.schemas.PostOut
    -- it carries fields (author, like_count, media, mentioned_game_ids)
    PostOut doesn't, assembled from other modules' read interfaces rather
    than the Post row alone.

    `reply_count` counts direct replies, `repost_count` reposts plain and
    quote, both leaving out soft-deleted authors. `reposted_by_viewer` is
    whether the viewer has a *plain* repost of this post (false for a
    guest). `reposted_post` is, on a repost, the view of the post it
    reposts, one level deep (its own `reposted_post` is always null); null
    on every other post and when the original is hidden.
    `reposted_post_deleted` is true on a repost whose original its owner
    deleted (its `reposted_post` is then null, and the client shows a "Post
    deleted" placeholder); false everywhere else, including a repost whose
    original is hidden only because its author is deactivated.

    `replied_post` / `replied_post_deleted` (POSTS-009) are the same pair
    for a reply's parent: the parent's own view (its counts and viewer
    flags), one level deep (its own `replied_post` and `reposted_post` are
    null). A plain repost parent stands for its original; a quote parent is
    the quote. Null and false on every post that is not a reply.

    `data_link` is the post's own attachment in PostOut's shape (a plain
    repost has none; its `reposted_post` carries the original's), and
    `data_link_preview` that attachment's events/ (for a pick,
    predictions/) preview: null without a link, or when its target has no
    preview. Legacy EventMention rows produce `mentioned_game_ids` only,
    never either field."""

    id: int
    text: str | None
    is_reply: bool
    parent_post_id: int | None
    is_repost: bool
    original_post_id: int | None
    created_at: datetime
    author: AuthorView
    like_count: int
    liked_by_viewer: bool
    reply_count: int
    repost_count: int
    reposted_by_viewer: bool
    media: list[MediaItemView]
    mentioned_game_ids: list[int]
    reposted_post: PostView | None
    reposted_post_deleted: bool
    replied_post: PostView | None
    replied_post_deleted: bool
    data_link: DataLinkOut | None
    data_link_preview: DataLinkPreview | None


class _Previews:
    """The previews of every link in one assemble_post_views pass: one
    batch read per link type (events/' three, predictions/' pick_previews),
    skipped when no link has that type."""

    def __init__(self, session: Session, links: Collection[DataLink]) -> None:
        game_ids = {link.ref_id for link in links if link.type == "game_final"}
        line_ids = {link.ref_id for link in links if link.type == "player_game"}
        career_keys = {
            (link.ref_id, link.scope or "") for link in links if link.type == "player_career"
        }
        self._games = game_final_previews(session, game_ids) if game_ids else {}
        self._lines = player_game_previews(session, line_ids) if line_ids else {}
        self._careers = player_career_previews(session, career_keys) if career_keys else {}
        pick_ids = {link.ref_id for link in links if link.type == "pick"}
        self._picks = pick_previews(session, pick_ids) if pick_ids else {}

    def for_link(self, link: DataLink | None) -> DataLinkPreview | None:
        """`link`'s preview: the dataclass's fields plus the link's type, a
        TeamRef as a nested object. None without a link or a preview."""
        if link is None:
            return None
        if link.type == "game_final":
            game = self._games.get(link.ref_id)
            if game is None:
                return None
            return GameFinalPreviewView(type="game_final", **dataclasses.asdict(game))
        if link.type == "player_game":
            line = self._lines.get(link.ref_id)
            if line is None:
                return None
            return PlayerGamePreviewView(type="player_game", **dataclasses.asdict(line))
        if link.type == "pick":
            pick = self._picks.get(link.ref_id)
            if pick is None:
                return None
            return PickPreviewView(type="pick", **dataclasses.asdict(pick))
        career = self._careers.get((link.ref_id, link.scope or ""))
        if career is None:
            return None
        return PlayerCareerPreviewView(type="player_career", **dataclasses.asdict(career))


def assemble_post_views(
    session: Session,
    posts: Sequence[Post],
    *,
    viewer_id: int | None,
) -> list[PostView]:
    """Builds one PostView per post in `posts`, preserving order. A post
    whose author can't be resolved via get_public_profiles (soft-deleted --
    normally already excluded by app.posts.service.query_feed_posts/
    replies_to, but handled defensively here too, e.g. a soft-delete
    racing this call) is silently dropped rather than raised on."""
    if not posts:
        return []

    original_ids = {
        post.original_post_id
        for post in posts
        if post.is_repost and post.original_post_id is not None
    }
    parent_ids = {
        post.parent_post_id for post in posts if post.is_reply and post.parent_post_id is not None
    }
    # The page's own rows win over a refetched copy of the same id.
    every_post: dict[int, Post] = {**posts_by_ids(session, original_ids | parent_ids)}
    every_post.update({post.id: post for post in posts})
    # A text-less repost parent may be a plain repost, which stands for its
    # original: fetch those originals before the batched reads, so they are
    # in the same set. Media, read below, settles which ones are plain.
    stand_in_ids = {
        parent.original_post_id
        for parent_id in parent_ids
        if (parent := every_post.get(parent_id)) is not None
        and _is_text_less_repost(parent)
        and parent.original_post_id is not None
    }
    every_post.update(posts_by_ids(session, stand_in_ids - every_post.keys()))
    deleted = deleted_post_ids(session, original_ids | parent_ids | stand_in_ids)

    post_ids = list(every_post)
    author_ids = {
        post.author_id
        for post in every_post.values()
        if post.author_id is not None and post.deleted_at is None
    }
    links = {post.id: post.data_link for post in every_post.values()}

    authors = get_public_profiles(session, author_ids)
    likes = like_counts(session, post_ids)
    liked = liked_post_ids(session, viewer_id, post_ids) if viewer_id is not None else set()
    replies = reply_counts(session, post_ids)
    reposts = repost_counts(session, post_ids)
    reposted = reposted_post_ids(session, viewer_id, post_ids) if viewer_id is not None else set()
    mentions_by_post = mentioned_game_ids_by_post(session, post_ids)
    media_by_post = processed_media_for_posts(session, post_ids)
    previews = _Previews(session, [link for link in links.values() if link is not None])

    # Every view without its reposted_post first: these are both the page's
    # views and the one-level-deep inner views.
    flat: dict[int, PostView] = {}
    for post in every_post.values():
        if post.author_id is None or post.deleted_at is not None:
            continue
        author = authors.get(post.author_id)
        if author is None:
            continue

        link = links[post.id]
        flat[post.id] = PostView(
            id=post.id,
            text=post.text,
            is_reply=post.is_reply,
            parent_post_id=post.parent_post_id,
            is_repost=post.is_repost,
            original_post_id=post.original_post_id,
            created_at=post.created_at,
            author=AuthorView(
                id=author.id,
                username=author.username,
                profile_picture_media_id=author.profile_picture_media_id,
                avatar_inner_color=author.avatar_inner_color,
                avatar_outer_color=author.avatar_outer_color,
                profile_picture_key=author.profile_picture_key,
            ),
            like_count=likes.get(post.id, 0),
            liked_by_viewer=post.id in liked,
            reply_count=replies.get(post.id, 0),
            repost_count=reposts.get(post.id, 0),
            reposted_by_viewer=post.id in reposted,
            media=[
                MediaItemView(
                    id=media.id,
                    s3_key_public=media.s3_key_public,
                    s3_key_thumbnail=media.s3_key_thumbnail,
                )
                for media in media_by_post.get(post.id, [])
            ],
            mentioned_game_ids=mentions_by_post.get(post.id, []),
            reposted_post=None,
            reposted_post_deleted=False,
            replied_post=None,
            replied_post_deleted=False,
            data_link=None if link is None else DataLinkOut.model_validate(link),
            data_link_preview=previews.for_link(link),
        )

    def shown_as_parent(parent_id: int) -> tuple[PostView | None, bool]:
        """A reply's (replied_post, replied_post_deleted). `flat` views are
        already cut at one level, so they nest as they are."""
        if parent_id in deleted:
            return None, True
        parent = every_post.get(parent_id)
        if parent is None:  # hidden: its author is deactivated
            return None, False
        if (
            _is_text_less_repost(parent)
            and parent.original_post_id is not None
            and not media_by_post.get(parent.id)
        ):
            if parent.original_post_id in deleted:
                return None, True
            return flat.get(parent.original_post_id), False
        return flat.get(parent_id), False

    views: list[PostView] = []
    for post in posts:
        view = flat.get(post.id)
        if view is None:
            continue
        if post.is_repost and post.original_post_id is not None:
            if post.original_post_id in deleted:
                view = view.model_copy(update={"reposted_post_deleted": True})
            elif (inner := flat.get(post.original_post_id)) is not None:
                view = view.model_copy(update={"reposted_post": inner})
        if post.is_reply and post.parent_post_id is not None:
            replied, replied_deleted = shown_as_parent(post.parent_post_id)
            view = view.model_copy(
                update={"replied_post": replied, "replied_post_deleted": replied_deleted}
            )
        views.append(view)
    return views


def _is_text_less_repost(post: Post) -> bool:
    """A repost with no text: plain unless it carries media (the card's
    isPlainRepost rule, and app.posts.service's)."""
    return post.is_repost and not post.text

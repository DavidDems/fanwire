"""feed/ HTTP routes.

Security: public feed/thread routes use get_optional_current_user (users/'s auth
dependency, the sanctioned cross-module contact point) -- no Authorization
header at all is a guest request (the guest feed / a guest's read of a
thread), a valid token personalizes GET /feed, and a *present but invalid*
token still 401s, inherited from get_optional_current_user itself. Reading
a feed/thread never requires being logged in, matching GET /posts/... and
GET /events/...'s guest-read precedent.

History is private: get_current_user requires a verified token and an active
account, and the route reads only that caller's activity.

No tables, no migrations here -- feed/ is a pure computation layer over
posts/users/media/events' public read functions (0x00-architecture.md
Connection rule; wiki/CodeContext/Modules/0x06-feed.md).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.dependencies import get_session
from app.feed.cursor import HomeFeedCursor
from app.feed.history import HistoryPosition, decode_history_cursor
from app.feed.schemas import FeedPage, HistoryPage, HomeFeedPage, ThreadView
from app.feed.sequence import home_feed_batch
from app.feed.views import assemble_post_views
from app.feed.weights import DEFAULT_LIMIT
from app.posts.models import Post
from app.posts.service import (
    HistoryTab,
    deleted_post_ids,
    query_feed_posts,
    query_history_posts,
    replies_to,
)
from app.users.dependencies import get_current_user, get_optional_current_user
from app.users.models import User

router = APIRouter(prefix="/feed", tags=["feed"])

_DEFAULT_LIMIT = 20
_MAX_LIMIT = 50


@router.get("/history", response_model=HistoryPage)
def get_history(
    tab: HistoryTab = "posts",
    cursor: str | None = None,
    limit: int = Query(default=_DEFAULT_LIMIT, ge=1, le=_MAX_LIMIT),
    viewer: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> HistoryPage:
    """Only the authenticated active caller's activity; never a requested user id."""
    position = decode_history_cursor(cursor, tab)
    rows = query_history_posts(
        session,
        user_id=viewer.id,
        tab=tab,
        before_id=position.post_id if position else None,
        before_liked_at=position.liked_at if position else None,
        limit=limit + 1,
    )
    page = rows[:limit]
    next_cursor = None
    if len(rows) > limit:
        post, liked_at = page[-1]
        next_cursor = HistoryPosition(tab=tab, post_id=post.id, liked_at=liked_at).encode()
    return HistoryPage(
        items=assemble_post_views(session, [post for post, _ in page], viewer_id=viewer.id),
        next_cursor=next_cursor,
    )


@router.get("", response_model=HomeFeedPage)
def get_feed(
    cursor: str | None = None,
    limit: int = Query(default=DEFAULT_LIMIT, ge=1, le=_MAX_LIMIT),
    viewer: User | None = Depends(get_optional_current_user),
    session: Session = Depends(get_session),
) -> HomeFeedPage:
    """The home feed's seeded weighted-random sequence (ADR 0056,
    app.feed.sequence), for guests and viewers alike. No cursor starts a
    new sequence; a cursor that does not decode, or names a position
    outside 0..99, is 422."""
    decoded = None
    if cursor is not None:
        try:
            decoded = HomeFeedCursor.decode(cursor)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="Invalid feed cursor") from exc
    batch = home_feed_batch(session, viewer, decoded, limit)
    return HomeFeedPage(
        items=assemble_post_views(
            session, batch.posts, viewer_id=viewer.id if viewer is not None else None
        ),
        next_cursor=batch.next_cursor.encode() if batch.next_cursor is not None else None,
        end=batch.end,
        reset=batch.reset,
    )


@router.get("/user/{user_id}", response_model=FeedPage)
def get_user_posts(
    user_id: int,
    before_id: int | None = None,
    limit: int = Query(default=_DEFAULT_LIMIT, ge=1, le=_MAX_LIMIT),
    viewer: User | None = Depends(get_optional_current_user),
    session: Session = Depends(get_session),
) -> FeedPage:
    """One author's posts, for their profile: the feed's own selection of
    that author (top-level posts, reposts, liked replies; visible ones
    only), paged exactly as GET /feed is. Readable signed out, as a profile
    is. An unknown or deactivated author is an empty page --
    assemble_post_views drops a deactivated author's posts, and the
    profile's own GET /users/{user_id} is what answers 404."""
    posts = query_feed_posts(
        session, author_ids={user_id}, mentioned_game_ids=None, before_id=before_id, limit=limit
    )
    items = assemble_post_views(
        session,
        posts,
        viewer_id=viewer.id if viewer is not None else None,
    )
    next_before_id = posts[-1].id if len(posts) == limit else None
    return FeedPage(items=items, next_before_id=next_before_id)


@router.get("/thread/{post_id}", response_model=ThreadView)
def get_thread(
    post_id: int,
    viewer: User | None = Depends(get_optional_current_user),
    session: Session = Depends(get_session),
) -> ThreadView:
    """A root its owner deleted answers 200 with `root` null and its
    surviving replies; a root hidden only by a deactivated author is 404,
    as an unknown one is."""
    root_post = session.get(Post, post_id)
    if root_post is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")
    root_deleted = post_id in deleted_post_ids(session, [post_id])

    replies = replies_to(session, post_id)
    views = assemble_post_views(
        session,
        replies if root_deleted else [root_post, *replies],
        viewer_id=viewer.id if viewer is not None else None,
    )
    views_by_id = {view.id: view for view in views}

    root_view = views_by_id.get(post_id)
    if root_view is None and not root_deleted:
        # The root exists but assemble_post_views dropped it (its author is
        # soft-deleted) -- same not-found outcome as an unknown post.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

    reply_views = [views_by_id[reply.id] for reply in replies if reply.id in views_by_id]
    return ThreadView(root=root_view, root_deleted=root_deleted, replies=reply_views)

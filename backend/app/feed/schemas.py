"""Response envelopes for feed/'s routes -- kept separate from
app.feed.views.PostView, which search/ (a later unit, per this unit's task
brief) also needs to import without pulling in these route-level wrapper
shapes.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from app.feed.views import PostView


class FeedPage(BaseModel):
    """GET /feed/user/{id}: one author's posts, newest first."""

    items: list[PostView]
    next_before_id: int | None


class HomeFeedPage(BaseModel):
    """GET /feed: one batch of the seeded weighted-random sequence (ADR
    0056). `next_cursor` is null exactly when `end` is set; `reset` is true
    when the cursor's followed set no longer matched, so this is a fresh
    first page under a new seed."""

    items: list[PostView]
    next_cursor: str | None
    end: Literal["exhausted", "capped"] | None
    reset: bool


class HistoryPage(BaseModel):
    items: list[PostView]
    next_cursor: str | None


class ThreadView(BaseModel):
    """A post and its direct replies. `root` is null, and `root_deleted`
    true, only when its owner deleted the root (POSTS-004): the surviving
    replies stay readable under a "removed by the author" card."""

    root: PostView | None
    root_deleted: bool
    replies: list[PostView]

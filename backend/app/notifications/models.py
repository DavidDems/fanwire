"""SQLAlchemy 2.0 declarative models for notifications/: Notification and
NotificationPreference.

Schema and rationale: wiki/CodeContext/Modules/0x05-notifications.md.
Every table uses a bigint identity primary key, never UUID, per
wiki/CodeContext/Modules/0x00-architecture.md "Cross-cutting conventions".

Per wiki/CodeContext/Modules/0x00-architecture.md "Connection rule",
notifications/ may only reach into users/ through its User table (real FK
targets for recipient_user_id/actor_user_id) -- it must not import from
app.posts/app.media/app.events, or either module's internal classes,
outside the one narrow read-only lookup documented in
app.notifications.consumer's module docstring.

`reference_id` implements wiki/CodeContext/Modules/0x05-notifications.md
"Open decisions" #1's recommendation as-is (now resolved, not a settled
alternative): a single nullable polymorphic column, validated at the
application layer (app.notifications.consumer), not a DB-level FK -- it
can't point at two different tables (users.id for `follow`, posts.id for
`reply`/`repost`).

`type` is stored as a native Postgres enum, same style as
app.media.models.MediaStatus -- SQLAlchemy's default Enum(...) stores each
member's *name* (e.g. "FOLLOW"), not its .value ("follow"), matching that
precedent exactly.

`picks_settled` (ADR 0037) carries its summary in six typed, nullable
columns (the counts, the void game id and `picks_day`, the game day), null on every other
type; a unique partial index on (recipient_user_id, picks_day) keeps one row
per user per day: the four counts are all set or all null
(CHECK ck_notifications_picks_summary), and void_nba_game_id (no FK: it names
an nba_games row in predictions/'s world) is set only alongside them. The
CHECK never names the enum value, because migration e4b7d1a9c3f6 adds that
value in the same transaction, where using it is unsafe.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Identity,
    Index,
    Integer,
    text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db import Base
from app.users.models import User  # noqa: F401 -- real FK target for recipient/actor user ids


class NotificationType(enum.Enum):
    """Closed set per wiki/CodeContext/Modules/0x05-notifications.md
    business rules. `picks_settled` is in-app only (ADR 0037); so is `like`
    (ADR 0055), sent for a post's first 10 likes only."""

    FOLLOW = "follow"
    REPLY = "reply"
    REPOST = "repost"
    PICKS_SETTLED = "picks_settled"
    LIKE = "like"


PICKS_SUMMARY_CHECK = (
    "num_nulls(picks_won, picks_lost, picks_voided, picks_points) IN (0, 4)"
    " AND (picks_won IS NULL OR picks_won >= 0)"
    " AND (picks_lost IS NULL OR picks_lost >= 0)"
    " AND (picks_voided IS NULL OR picks_voided >= 0)"
    " AND (void_nba_game_id IS NULL OR picks_won IS NOT NULL)"
    " AND (picks_day IS NULL OR picks_won IS NOT NULL)"
)


@dataclass(frozen=True)
class PicksSummary:
    """A picks_settled row's numbers; the frontend writes the sentence."""

    won: int
    lost: int
    voided: int
    points: int
    void_nba_game_id: int | None


class Notification(Base):
    """One notification for `recipient_user_id`. Reads/writes are always
    scoped to the recipient -- see app.notifications.routes. Soft-delete via
    `cleared_at`, matching the soft-delete pattern already used for
    User/Post."""

    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint(PICKS_SUMMARY_CHECK, name="ck_notifications_picks_summary"),
        # One picks_settled row per user per game day: what lets the consumer
        # upsert, so a re-run of a corrected day cannot add a duplicate. Only
        # picks rows carry a day, so the predicate need not name the enum label
        # (a from-scratch upgrade adds it in the same transaction, where it is
        # unusable, see the module docstring). NULL days (older rows) are not
        # indexed, so they never clash.
        Index(
            "uq_notifications_picks_day",
            "recipient_user_id",
            "picks_day",
            unique=True,
            postgresql_where=text("picks_day IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    recipient_user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id"), nullable=False, index=True
    )
    type: Mapped[NotificationType] = mapped_column(
        Enum(NotificationType, name="notification_type"), nullable=False
    )
    actor_user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False)
    # Polymorphic by `type` -- see module docstring. No DB-level FK: it
    # points at users.id for `follow` and posts.id for `reply`/`repost`/`like`.
    reference_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    # picks_settled only; null on every other type -- see module docstring.
    picks_won: Mapped[int | None] = mapped_column(Integer, nullable=True)
    picks_lost: Mapped[int | None] = mapped_column(Integer, nullable=True)
    picks_voided: Mapped[int | None] = mapped_column(Integer, nullable=True)
    picks_points: Mapped[int | None] = mapped_column(Integer, nullable=True)
    void_nba_game_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    # The US Eastern game day the summary covers; null on rows from before the
    # column and on every other type.
    picks_day: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Soft-delete marker for "clear notifications"; NULL = active.
    cleared_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    @property
    def picks(self) -> PicksSummary | None:
        """The picks summary, or None when the row carries none (every type
        but picks_settled). The CHECK keeps the four counts all-or-none."""
        if (
            self.picks_won is None
            or self.picks_lost is None
            or self.picks_voided is None
            or self.picks_points is None
        ):
            return None
        return PicksSummary(
            won=self.picks_won,
            lost=self.picks_lost,
            voided=self.picks_voided,
            points=self.picks_points,
            void_nba_game_id=self.void_nba_game_id,
        )


class NotificationPreference(Base):
    """One row per user, the only preference flag for v1 -- there is no
    in-app equivalent, in-app notifications cannot be disabled per business
    rule."""

    __tablename__ = "notification_preferences"

    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), primary_key=True)
    email_notifications_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )

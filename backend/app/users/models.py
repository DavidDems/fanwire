"""SQLAlchemy 2.0 declarative models for users/: User and Follow.

Schema and rationale: wiki/CodeContext/Modules/0x01-users.md.
Every table uses a bigint identity primary key, never UUID, per
wiki/CodeContext/Modules/0x00-architecture.md "Cross-cutting conventions".

Per wiki/CodeContext/Modules/0x00-architecture.md "Connection rule", users/
may only reach into events/ through its Team table (a read-only FK target
for preferred_team_id) — it never queries/writes Team rows itself — and
into media/ via a real `ForeignKey("media.id")` on profile_picture_media_id
— it must not import from app.posts or either module's internal classes.

profile_picture_media_id deliberately does NOT import app.media.models.Media
(unlike the Team/User "real FK target" imports elsewhere in this codebase):
app.media.models already imports app.posts.models (for its own post_id FK),
and app.posts.models imports this module (app.users.models) for author_id
etc. An eager `from app.media.models import Media` here would close a real
3-module import cycle (users -> media -> posts -> users), which fails at
import time (verified: `ImportError: cannot import name 'User' from
partially initialized module 'app.users.models'`). The FK works correctly
without the class import — SQLAlchemy resolves the `"media.id"` string
against Base.metadata lazily, and every entry point that touches the ORM
(alembic/env.py, test conftest/fixtures) already imports app.media.models
directly before any mapper configuration or DDL runs.

Separately, users and media also form a circular *table* dependency now
(media.uploader_id -> users.id, users.profile_picture_media_id -> media.id)
— nothing to do with the Python import graph. `Base.metadata.create_all()`
needs a single linear table-creation order and can't find one across a
two-table FK cycle, raising `CircularDependencyError` (verified). The
profile_picture_media_id FK below is marked `use_alter=True`, which tells
SQLAlchemy to defer that one constraint to a post-create `ALTER TABLE`
instead of requiring it at `CREATE TABLE media` time — breaking the cycle.
The Alembic migration for this FK is a separate `ALTER TABLE ... ADD
CONSTRAINT` for the same reason.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    PrimaryKeyConstraint,
    Text,
    UniqueConstraint,
    false,
)
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db import Base
from app.events.models import Team  # noqa: F401 — read-only FK target, see module docstring

# app.media.models.Media is NOT imported here — see module docstring for why
# (it would close a real users -> media -> posts -> users import cycle).


class User(Base):
    """Local profile projection keyed by `cognito_sub`. Cognito is the sole
    owner of credentials/MFA/token issuance — no password/email column
    exists here, see wiki/CodeContext/Modules/0x01a-users-schema.md."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    cognito_sub: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    username: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    # PII, required at row-creation time: collected by POST /users at profile
    # creation, not by Cognito registration — see
    # wiki/CodeContext/Modules/0x01-users.md "Open decisions".
    date_of_birth: Mapped[date] = mapped_column(Date, nullable=False)
    preferred_team_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("teams.id"), nullable=True
    )
    # Real FK now that media/'s Media table exists. Media's class is
    # deliberately not imported into this module, and the constraint is
    # use_alter=True — see module docstring for both. See
    # wiki/CodeContext/Modules/0x01a-users-schema.md.
    profile_picture_media_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("media.id", use_alter=True, name="fk_users_profile_picture_media_id_media"),
        nullable=True,
    )
    # USERS-005: the avatar's colours, keys from the team palette. The
    # allowlists are app.users.schemas.AvatarInnerColor/AvatarOuterColor,
    # checked at the request boundary. Null is the default initials.
    avatar_inner_color: Mapped[str | None] = mapped_column(Text, nullable=True)
    avatar_outer_color: Mapped[str | None] = mapped_column(Text, nullable=True)
    # USERS-012 (ADR 0046 item 6): the ID token's email_verified claim, synced
    # by app.users.service.sync_email_verified only when it differs. The one
    # copy of Cognito verification state here; global leaderboards read it
    # through verified_user_ids instead of asking Cognito per row.
    email_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    # Soft-delete marker; null = active row. Never a bare boolean, so *when*
    # a row was deactivated is explicit rather than inferred — see
    # wiki/CodeContext/Modules/0x01a-users-schema.md Design principles tie-ins.
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Full-text search index for search/'s account search
    # (wiki/CodeContext/Modules/0x07-search.md) -- search/ owns no tables,
    # so this column (and its GIN index below) lives here, the schema's
    # single source of truth, per 0x00-architecture.md's Connection rule.
    # A generated, persisted (STORED) column: Postgres keeps it current on
    # every INSERT/UPDATE automatically, no trigger to maintain. description
    # IS included (resolves 0x07-search.md's prior open decision).
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(
            "to_tsvector('simple', username || ' ' || coalesce(description, ''))",
            persisted=True,
        ),
        nullable=True,
    )

    __table_args__ = (
        Index("ix_users_search_vector", "search_vector", postgresql_using="gin"),
        # Usernames are unique regardless of case (USERS-011, ADR 0042), beside
        # the case-sensitive UNIQUE(username) above. Display keeps the typed
        # case (ADR 0010); only uniqueness folds it. create_user leaves a
        # case-only duplicate to this index's IntegrityError, the same 409 as
        # an exact duplicate. See wiki/CodeContext/Modules/0x01a-users-schema.md.
        Index("ux_users_username_lower", func.lower(username), unique=True),
    )


class Follow(Base):
    """Join-table state: who-follows-whom. No `deleted_at` — unfollow is a
    real row delete, not a soft-delete, per wiki/CodeContext/Modules/
    0x01d-users-follow.md."""

    __tablename__ = "follows"

    follower_user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id"), nullable=False
    )
    followed_user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        # Composite PK doubles as the "follow a given user at most once"
        # uniqueness constraint — no separate UniqueConstraint needed.
        PrimaryKeyConstraint("follower_user_id", "followed_user_id"),
        CheckConstraint("follower_user_id <> followed_user_id", name="ck_follows_no_self_follow"),
    )


class AccountAuthority(Base):
    """Security authority survives removal of every personal profile row."""

    __tablename__ = "account_authorities"
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    issuer: Mapped[str] = mapped_column(Text, nullable=False)
    cognito_sub: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False, default="active")
    generation: Mapped[int] = mapped_column(BigInteger, nullable=False, default=1)
    inactive_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        UniqueConstraint("issuer", "cognito_sub", name="uq_account_authority_subject"),
        CheckConstraint("state IN ('active','inactive','deleting','deleted')", name="ck_account_authority_state"),
        CheckConstraint("generation > 0", name="ck_account_authority_generation"),
    )


class AccountOperation(Base):
    """Durable local work record; no provider secrets or raw errors."""

    __tablename__ = "account_operations"
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    authority_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("account_authorities.id"), nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    operation_id: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    stage: Mapped[str] = mapped_column(Text, nullable=False, default="objects")
    generation: Mapped[int] = mapped_column(BigInteger, nullable=False, default=1)
    user_id: Mapped[int | None] = mapped_column(BigInteger)
    post_ids: Mapped[list[int]] = mapped_column(JSON, nullable=False, default=list)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    lease_epoch: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    __table_args__ = (
        Index("uq_account_delete_intent", "authority_id", unique=True, postgresql_where=(kind == "delete")),
        Index("ix_account_work_due", "kind", "next_attempt_at"),
        CheckConstraint("kind IN ('delete','deactivate','recover')", name="ck_account_operation_kind"),
        CheckConstraint("status IN ('in_progress','retrying','completed')", name="ck_account_operation_status"),
    )


class AccountDeletionObject(Base):
    """Retained exact object identity, including possible late pipeline output."""

    __tablename__ = "account_deletion_objects"
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    operation_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("account_operations.id"), nullable=False)
    bucket: Mapped[str] = mapped_column(Text, nullable=False)
    key: Mapped[str] = mapped_column(Text, nullable=False)
    removed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    __table_args__ = (UniqueConstraint("operation_id", "bucket", "key", name="uq_account_deletion_object"),)

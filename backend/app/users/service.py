"""Plain functions operating on an injected Session — no service class, no
hidden session/state (KISS, wiki/CodeContext/Standards/design-principles.md).

See wiki/CodeContext/Modules/0x01-users.md for the User/Follow behavior
these implement.
"""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, datetime
from typing import cast

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.eventbus import PostEventBus
from app.events.models import Team

# Per wiki/CodeContext/Modules/0x00-architecture.md "Connection rule", this
# is the one place users/ reads Media directly -- the same narrow,
# documented cross-module read app.posts.facade.PublishPostFacade already
# does for the same reason (confirming an attached/referenced Media row is
# Processed before letting it be used). users/ only ever stores the
# resulting Media.id (wiki/CodeContext/Modules/0x01b-users-auth.md Security
# section) -- it never mutates Media.status, only reads it via the
# MediaStatus enum.
from app.media.models import Media, MediaStatus
from app.users.lifecycle import fence_users, prepare_profile
from app.users.lifecycle import transition as transition_account
from app.users.models import Follow, User
from app.users.schemas import AvatarInnerColor, AvatarOuterColor

USER_FOLLOWED = "UserFollowed"


class UserNotFoundError(ValueError):
    """Raised by soft_delete_user and recover_user when the id doesn't
    resolve to any User row. Fail fast, per wiki/CodeContext/Standards/
    design-principles.md. A repeat deactivation or recovery is not an
    error (USERS-003): both are idempotent no-ops."""


class SelfFollowError(ValueError):
    """Raised by follow() when follower_user_id == followed_user_id."""


class AlreadyFollowingError(ValueError):
    """Raised by follow() when the (follower, followed) pair already
    exists."""


class NotFollowingError(ValueError):
    """Raised by unfollow() when the (follower, followed) pair doesn't
    exist."""


class InvalidPreferredTeamError(ValueError):
    """Raised by update_profile when preferred_team_id doesn't reference an
    existing Team row. 422, not 409 (judgment call -- see
    wiki/CodeContext/Modules/0x01c-users-routes.md): POST /users' generic 409
    folds duplicate cognito_sub/username/bad team into one
    IntegrityError-driven response because create_user has nothing else to
    pre-check. update_profile already does an explicit pre-check for
    profile_picture_media_id (no DB constraint could enforce "owned by the
    caller and Processed"), so validating preferred_team_id the same
    explicit way and reporting both failures as 422 (unprocessable
    request content) is simpler than splitting one endpoint's validation
    errors across two status codes."""


class InvalidProfilePictureError(ValueError):
    """Raised by update_profile when profile_picture_media_id doesn't
    resolve to a Media row uploaded by the caller with status
    MediaStatus.PROCESSED."""


def create_user(
    session: Session,
    *,
    cognito_sub: str,
    username: str,
    date_of_birth: date,
    description: str | None = None,
    preferred_team_id: int | None = None,
    avatar_inner_color: AvatarInnerColor | None = None,
    avatar_outer_color: AvatarOuterColor | None = None,
    email_verified: bool = False,
) -> User:
    """Persist and return a new User row. A duplicate cognito_sub/username
    is left to surface as IntegrityError — the DB unique constraint is the
    source of truth, and a pre-check-then-insert here would just be a TOCTOU
    race (wiki/CodeContext/Standards/design-principles.md "Single source of
    truth")."""
    prepare_profile(session, cognito_sub)
    user = User(
        cognito_sub=cognito_sub,
        username=username,
        date_of_birth=date_of_birth,
        description=description,
        preferred_team_id=preferred_team_id,
        avatar_inner_color=avatar_inner_color,
        avatar_outer_color=avatar_outer_color,
        email_verified=email_verified,
    )
    session.add(user)
    session.commit()
    return user


def sync_email_verified(session: Session, user: User, email_verified: bool) -> None:
    """Store the ID token's email_verified claim on `user` when it differs
    (ADR 0046 item 6), so global leaderboards never ask Cognito per row.

    An unchanged claim issues no statement. A changed one is a single
    conditional UPDATE in its own committed transaction: it never moves
    updated_at (a verification is not a profile edit), and a later failure
    in the route neither loses it nor depends on it. The session's
    expire_on_commit=False keeps `user` loaded for the route."""
    if user.email_verified == email_verified:
        return
    session.execute(
        update(User)
        .where(User.id == user.id, User.email_verified.is_distinct_from(email_verified))
        .values(email_verified=email_verified, updated_at=User.updated_at)
    )
    session.commit()
    user.email_verified = email_verified


def soft_delete_user(session: Session, user_id: int) -> None:
    """Set deleted_at on the given User. Raises UserNotFoundError if no row
    has this id. Already deactivated: a no-op that keeps the first
    timestamp (and writes nothing)."""
    # Preserve the public missing-profile error. This unlocked read grants
    # no authority: the fence below refreshes and locks before any mutation.
    _get_user(session, user_id)
    fence_users(session, [user_id], allow_inactive=True)
    user = _get_user(session, user_id)
    if user.deleted_at is None:
        transition_account(session, user, "inactive")
        session.commit()


def recover_user(session: Session, user_id: int) -> User:
    """Clear deleted_at on the given User and return it. Raises
    UserNotFoundError if no row has this id. Writes User.deleted_at and
    nothing else -- posts, follows, likes and notifications were never
    touched by deactivation, so there is nothing else to restore. Already
    active: a no-op that writes nothing (not even updated_at)."""
    fence_users(session, [user_id], allow_inactive=True)
    user = _get_user(session, user_id)
    if user.deleted_at is not None:
        transition_account(session, user, "active")
        session.commit()
    return user


def _get_user(session: Session, user_id: int) -> User:
    user = session.get(User, user_id)
    if user is None:
        raise UserNotFoundError(f"No user with id={user_id!r}")
    return user


def follow(
    session: Session, *, event_bus: PostEventBus, follower_user_id: int, followed_user_id: int
) -> Follow:
    """Create a Follow row. Raises SelfFollowError before touching the DB
    if the ids are equal, and AlreadyFollowingError (checked first, for a
    clearer error than a raw IntegrityError — "already following" is an
    expected/common case) if the pair already exists.

    Publishes UserFollowed on event_bus after the commit — app.eventbus.
    PostEventBus is the app's one domain event bus, not posts/-exclusive
    despite the name (wiki/CodeContext/Modules/0x00-architecture.md
    "Cross-cutting conventions").
    """
    fence_users(session, [follower_user_id, followed_user_id])
    if follower_user_id == followed_user_id:
        raise SelfFollowError("A user cannot follow themselves")

    existing = session.scalar(
        select(Follow).where(
            Follow.follower_user_id == follower_user_id,
            Follow.followed_user_id == followed_user_id,
        )
    )
    if existing is not None:
        raise AlreadyFollowingError(
            f"User {follower_user_id!r} is already following {followed_user_id!r}"
        )

    row = Follow(follower_user_id=follower_user_id, followed_user_id=followed_user_id)
    session.add(row)
    session.commit()

    event_bus.publish(
        USER_FOLLOWED,
        {"follower_user_id": follower_user_id, "followed_user_id": followed_user_id},
    )
    return row


def unfollow(session: Session, *, follower_user_id: int, followed_user_id: int) -> None:
    """Hard-delete the Follow row — unfollow is a real delete, no
    soft-delete on Follow (wiki/CodeContext/Modules/0x01d-users-follow.md). Raises
    NotFollowingError if the pair doesn't exist."""
    fence_users(session, [follower_user_id, followed_user_id])
    row = session.scalar(
        select(Follow).where(
            Follow.follower_user_id == follower_user_id,
            Follow.followed_user_id == followed_user_id,
        )
    )
    if row is None:
        raise NotFollowingError(f"User {follower_user_id!r} is not following {followed_user_id!r}")

    session.delete(row)
    session.commit()


def update_profile(
    session: Session,
    user_id: int,
    *,
    fields_set: set[str],
    description: str | None = None,
    preferred_team_id: int | None = None,
    profile_picture_media_id: int | None = None,
    avatar_inner_color: AvatarInnerColor | None = None,
    avatar_outer_color: AvatarOuterColor | None = None,
) -> User:
    """Apply only the fields present in `fields_set` (pass
    `UpdateMeRequest.model_fields_set`) to the User with `user_id` --
    model_fields_set semantics: a field absent from the request body is
    left untouched, a field present with an explicit `null` clears it.
    `username`/`date_of_birth` aren't parameters here at all -- neither is
    editable via this function.

    Takes `user_id` rather than a `User` instance (unlike follow()/
    unfollow(), which take ids already) and re-fetches within `session` --
    same reasoning as soft_delete_user: the caller's User row may have been
    loaded in a different session (e.g. get_current_user's dependency
    caching in production vs. a route test overriding get_current_user with
    a detached instance), and mutating+committing a detached object bound
    to the wrong session wouldn't reliably persist.

    Raises InvalidPreferredTeamError / InvalidProfilePictureError -- see
    those classes for the 422 status-code judgment call -- before any
    field is applied, so a rejected update never partially applies.
    """
    fence_users(session, [user_id])
    user = session.scalar(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
    if user is None:
        raise UserNotFoundError(f"No active user with id={user_id!r}")

    if (
        "preferred_team_id" in fields_set
        and preferred_team_id is not None
        and session.get(Team, preferred_team_id) is None
    ):
        raise InvalidPreferredTeamError(f"No Team with id={preferred_team_id!r}")

    if "profile_picture_media_id" in fields_set and profile_picture_media_id is not None:
        media = session.get(Media, profile_picture_media_id)
        if (
            media is None
            or media.uploader_id != user_id
            or media.status is not MediaStatus.PROCESSED
        ):
            raise InvalidProfilePictureError(
                f"Media id={profile_picture_media_id!r} is not a Processed upload "
                "owned by this user"
            )

    if "description" in fields_set:
        user.description = description
    if "preferred_team_id" in fields_set:
        user.preferred_team_id = preferred_team_id
    if "profile_picture_media_id" in fields_set:
        user.profile_picture_media_id = profile_picture_media_id
    # The colours are independent of each other and of the picture: setting
    # one clears nothing. Their allowlists are UpdateMeRequest's Literal
    # types, checked at the request boundary.
    if "avatar_inner_color" in fields_set:
        user.avatar_inner_color = avatar_inner_color
    if "avatar_outer_color" in fields_set:
        user.avatar_outer_color = avatar_outer_color

    session.commit()
    return user


def followed_user_ids(session: Session, user_id: int) -> list[int]:
    """The ids of every user `user_id` follows. Public read helper (per
    wiki/CodeContext/Modules/0x00-architecture.md "Connection rule") for
    other modules (feed/, search/) to call instead of querying the Follow
    table directly. Reused by GET /users/me/following."""
    return list(
        session.scalars(
            select(Follow.followed_user_id).where(Follow.follower_user_id == user_id)
        ).all()
    )


def active_followed_user_ids(session: Session, user_id: int) -> list[int]:
    """The ids of the active (non-soft-deleted) users `user_id` follows, in
    one query. Public read helper for feed/ (FEED-003): a viewer whose
    follows are all deactivated follows nobody active. followed_user_ids
    stays all-follows for GET /users/me/following, so the follow button
    still knows about a deactivated followee."""
    return list(
        session.scalars(
            select(Follow.followed_user_id)
            .join(User, User.id == Follow.followed_user_id)
            .where(Follow.follower_user_id == user_id, User.deleted_at.is_(None))
        ).all()
    )


def verified_user_ids(session: Session, user_ids: Collection[int]) -> set[int]:
    """The given ids whose row exists, is active and has a verified email, in
    one query. Public read helper for predictions/' global leaderboards (ADR
    0040 item 2): one call covers both of the board's users rules."""
    if not user_ids:
        return set()
    return set(
        session.scalars(
            select(User.id).where(
                User.id.in_(user_ids),
                User.deleted_at.is_(None),
                User.email_verified.is_(True),
            )
        )
    )


def inactive_user_ids(session: Session) -> set[int]:
    """The ids of every deactivated user, in one query. Public read helper
    for predictions/' community split, which leaves their picks out. A
    removed account has no row, so it is not here."""
    return set(session.scalars(select(User.id).where(User.deleted_at.is_not(None))))


@dataclass(frozen=True)
class PublicProfile:
    """The subset of a User row other modules (feed/, search/) may read
    through this module's public interface -- never the ORM row itself, per
    wiki/CodeContext/Modules/0x00-architecture.md "Connection rule"."""

    id: int
    username: str
    profile_picture_media_id: int | None
    avatar_inner_color: AvatarInnerColor | None = None
    avatar_outer_color: AvatarOuterColor | None = None
    profile_picture_key: str | None = None


def get_public_profiles(session: Session, user_ids: Collection[int]) -> dict[int, PublicProfile]:
    """Batch lookup of public profile fields, keyed by id, for other
    modules to call instead of querying the User table directly.
    Soft-deleted users are excluded from the result entirely (never
    surfaced past this module)."""
    if not user_ids:
        return {}

    rows = session.execute(
        select(User, Media.s3_key_public)
        .outerjoin(
            Media,
            (Media.id == User.profile_picture_media_id) & (Media.status == MediaStatus.PROCESSED),
        )
        .where(User.id.in_(user_ids), User.deleted_at.is_(None))
    ).all()
    return {
        user.id: PublicProfile(
            id=user.id,
            username=user.username,
            profile_picture_media_id=user.profile_picture_media_id,
            avatar_inner_color=inner_color(user),
            avatar_outer_color=outer_color(user),
            profile_picture_key=picture_key,
        )
        for user, picture_key in rows
    }


def inner_color(user: User) -> AvatarInnerColor | None:
    """The user's stored inner colour, as its allowlist's type. The column is
    Text; every value in it came through UpdateMeRequest's Literal (or is
    null), so this narrows the type and checks nothing at run time."""
    return cast("AvatarInnerColor | None", user.avatar_inner_color)


def outer_color(user: User) -> AvatarOuterColor | None:
    """The user's stored outer colour, as its allowlist's type (see
    inner_color)."""
    return cast("AvatarOuterColor | None", user.avatar_outer_color)


def public_profile_picture_key(session: Session, user: User) -> str | None:
    """The public object key for a user's processed profile picture, if any."""
    if user.profile_picture_media_id is None:
        return None
    return session.scalar(
        select(Media.s3_key_public).where(
            Media.id == user.profile_picture_media_id,
            Media.status == MediaStatus.PROCESSED,
        )
    )


def account_created_at(session: Session, user_id: int) -> datetime | None:
    """When user_id's account was created, for other modules to call
    instead of querying the User table directly (posts/' spam scorer reads
    an author's account age through it). Same exclusion rule as
    get_public_profiles: None for an unknown or soft-deleted user."""
    return session.scalar(
        select(User.created_at).where(User.id == user_id, User.deleted_at.is_(None))
    )


def follower_count(session: Session, user_id: int) -> int:
    """Number of active (non-soft-deleted) users following user_id. Computed
    with a simple count query, no denormalized counter column (YAGNI) --
    wiki/CodeContext/Modules/0x01c-users-routes.md."""
    return (
        session.scalar(
            select(func.count())
            .select_from(Follow)
            .join(User, User.id == Follow.follower_user_id)
            .where(Follow.followed_user_id == user_id, User.deleted_at.is_(None))
        )
        or 0
    )


def following_count(session: Session, user_id: int) -> int:
    """Number of active (non-soft-deleted) users user_id follows. See
    follower_count."""
    return (
        session.scalar(
            select(func.count())
            .select_from(Follow)
            .join(User, User.id == Follow.followed_user_id)
            .where(Follow.follower_user_id == user_id, User.deleted_at.is_(None))
        )
        or 0
    )


# Only [A-Za-z0-9_] survives per token -- everything else (quotes,
# semicolons, tsquery operator syntax like ":*"/"&|!()", "%", etc.) is
# stripped before the string ever reaches Postgres, per
# wiki/CodeContext/Modules/0x07-search.md's injection-safety requirement.
_SEARCH_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")


def _build_prefix_tsquery(query: str) -> str | None:
    """Splits `query` into tokens, keeping only [A-Za-z0-9_] characters per
    token and dropping empties, then joins as "tok1:* & tok2:*" for prefix
    matching ("dav" finds "david"). Returns None when no token survives --
    the caller must return [] without ever querying in that case."""
    tokens = _SEARCH_TOKEN_RE.findall(query)
    if not tokens:
        return None
    return " & ".join(f"{token}:*" for token in tokens)


def search_users(session: Session, query: str, *, limit: int, offset: int) -> list[User]:
    """Full-text search over User.search_vector (username + description),
    prefix-matched, excluding soft-deleted users. The tsquery string built
    by _build_prefix_tsquery is always bound as a parameter to
    to_tsquery('simple', :q) -- func.to_tsquery(...) below passes it as a
    bind parameter, never interpolated into SQL text -- per
    wiki/CodeContext/Modules/0x07-search.md and
    wiki/CodeContext/Standards/security.md. Ordered by ts_rank desc, then
    id, matching wiki/CodeContext/Modules/0x07-search.md."""
    tsquery_str = _build_prefix_tsquery(query)
    if tsquery_str is None:
        return []

    tsquery = func.to_tsquery("simple", tsquery_str)
    stmt = (
        select(User)
        .where(User.deleted_at.is_(None))
        .where(User.search_vector.op("@@")(tsquery))
        .order_by(func.ts_rank(User.search_vector, tsquery).desc(), User.id)
        .limit(limit)
        .offset(offset)
    )
    return list(session.scalars(stmt).all())


def deletion_account_id(session: Session, cognito_sub: str) -> int | None:
    """Resolve and lock the identity's local account for permanent removal."""
    return session.scalar(select(User.id).where(User.cognito_sub == cognito_sub).with_for_update())


def clear_account_picture(session: Session, user_id: int) -> None:
    """Break the user/media FK cycle without committing."""
    session.execute(update(User).where(User.id == user_id).values(profile_picture_media_id=None))


def remove_account_user(session: Session, user_id: int) -> None:
    """Remove follows and the account after other modules remove their references."""
    session.execute(
        delete(Follow).where(
            or_(
                Follow.follower_user_id == user_id,
                Follow.followed_user_id == user_id,
            )
        )
    )
    session.execute(delete(User).where(User.id == user_id))

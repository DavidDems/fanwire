"""Plain functions operating on an injected Session -- no service class, no
hidden session/state (KISS, wiki/CodeContext/Standards/design-principles.md,
matching app.users.service/app.posts.service's exact style).

processed_media_for_posts is media/'s public read interface for feed/ (a
later unit, per wiki/CodeContext/Modules/0x06-feed.md's Connection rule):
feed/ owns no tables of its own, so it reads Media through here instead of
querying app.media.models directly.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable
from dataclasses import dataclass
from typing import Any

from aws_lambda_powertools import Logger
from botocore.exceptions import BotoCoreError, ClientError  # type: ignore[import-untyped]
from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

from app.media.models import Media, MediaStatus
from app.posts.models import Post
from app.users.models import User

logger = Logger()

#: Images one remove_deleted_post_media call takes. At most six keys per image
#: and bucket, so a call is one request per bucket (S3's limit is 1,000 keys).
DELETED_POST_MEDIA_BATCH = 100


@dataclass(frozen=True)
class MediaView:
    """The subset of a Media row other modules (feed/, search/) may read
    through this module's public interface -- never the ORM row itself, per
    wiki/CodeContext/Modules/0x00-architecture.md "Connection rule". Same
    shape/reasoning as app.users.service.PublicProfile."""

    id: int
    s3_key_public: str | None
    s3_key_thumbnail: str | None


def processed_media_for_posts(
    session: Session, post_ids: Collection[int]
) -> dict[int, list[MediaView]]:
    """Batch lookup of a page's attached media, keyed by post id, Processed
    status only -- a still-scanning or rejected upload is never surfaced
    past this module. A post with no Processed media is absent from the
    result entirely. Ordered by Media.id for deterministic output."""
    if not post_ids:
        return {}

    rows = session.scalars(
        select(Media)
        .where(Media.post_id.in_(post_ids), Media.status == MediaStatus.PROCESSED)
        .order_by(Media.id)
    ).all()

    result: dict[int, list[MediaView]] = {}
    for row in rows:
        assert row.post_id is not None  # the query's `post_id IN (...)` excludes NULL
        result.setdefault(row.post_id, []).append(
            MediaView(
                id=row.id,
                s3_key_public=row.s3_key_public,
                s3_key_thumbnail=row.s3_key_thumbnail,
            )
        )
    return result


def _stored_keys(rows: Iterable[Media]) -> tuple[set[str], set[str]]:
    """Every (quarantine, public) key these rows can have, recorded or not:
    deleting a key that does not exist is not an error."""
    quarantine: set[str] = set()
    public: set[str] = set()
    for row in rows:
        quarantine |= {f"uploads/{row.id}/original.{ext}" for ext in ("jpg", "png", "webp")}
        public |= {
            f"media/{row.id}/{variant}.{ext}"
            for variant in ("public", "thumbnail")
            for ext in ("jpg", "png", "webp")
        }
        if row.s3_key_quarantine:
            quarantine.add(row.s3_key_quarantine)
        public |= {key for key in (row.s3_key_public, row.s3_key_thumbnail) if key}
    return quarantine, public


def remove_deleted_post_media(
    session: Session,
    *,
    get_s3_client: Callable[[], Any],
    quarantine_bucket: str,
    public_bucket: str,
    post_id: int | None = None,
    limit: int = DELETED_POST_MEDIA_BATCH,
) -> bool:
    """Delete the images of posts their owner deleted (ADR 0063): of
    `post_id`, or of any such post, at most `limit` images. The files go
    first and the row's keys after them, so a row that still has a key is the
    work left for the next run. Returns False when storage kept something.

    The row itself stays, without keys: the upload limit counts rows
    (app.media.rate_limit), and deleting one would hand its upload back.

    Two images are left alone: one its uploader also uses as a profile picture
    (it goes once that changes), and one uploaded by someone other than the
    post's author. No lock is held during the storage call; two runs at once
    delete the same files, which is harmless."""
    stmt = (
        select(Media)
        .join(Post, Media.post_id == Post.id)
        .where(
            Post.deleted_at.is_not(None),
            or_(Media.s3_key_public.is_not(None), Media.s3_key_thumbnail.is_not(None)),
            Media.uploader_id == Post.author_id,
            ~select(User.id).where(User.profile_picture_media_id == Media.id).exists(),
        )
        .order_by(Media.id)
        .limit(limit)
    )
    if post_id is not None:
        stmt = stmt.where(Media.post_id == post_id)
    rows = session.scalars(stmt).all()
    keys_by_media = {row.id: _stored_keys([row]) for row in rows}
    session.commit()
    if not keys_by_media:
        return True

    kept: set[str] = set()
    try:
        client = get_s3_client()
        for index, bucket in enumerate((quarantine_bucket, public_bucket)):
            keys = sorted(key for stored in keys_by_media.values() for key in stored[index])
            result = client.delete_objects(
                Bucket=bucket, Delete={"Objects": [{"Key": key} for key in keys]}
            )
            kept |= {str(error.get("Key")) for error in result.get("Errors", [])}
    except (BotoCoreError, ClientError) as exc:
        logger.warning("deleted post media kept", extra={"error": type(exc).__name__})
        return False

    removed = [
        media_id
        for media_id, (quarantine, public) in keys_by_media.items()
        if not kept & (quarantine | public)
    ]
    session.execute(
        update(Media)
        .where(Media.id.in_(removed))
        .values(s3_key_public=None, s3_key_thumbnail=None, s3_key_quarantine=None)
    )
    session.commit()
    if kept:
        logger.warning("deleted post media kept", extra={"kept_count": len(kept)})
    return not kept


def account_media_objects(
    session: Session, user_id: int, post_ids: Collection[int]
) -> tuple[list[str], list[str]]:
    """Lock and snapshot stored keys after any in-flight publication commits."""
    rows = session.scalars(
        select(Media)
        .where(
            or_(
                Media.uploader_id == user_id,
                Media.post_id.in_(post_ids),
            )
        )
        .order_by(Media.id)
        .with_for_update()
    ).all()
    quarantine, public = _stored_keys(rows)
    return sorted(quarantine), sorted(public)


def remove_account_media(session: Session, user_id: int, post_ids: Collection[int]) -> None:
    session.execute(
        delete(Media).where(
            or_(
                Media.uploader_id == user_id,
                Media.post_id.in_(post_ids),
            )
        )
    )

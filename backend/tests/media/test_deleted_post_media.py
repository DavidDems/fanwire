"""Deleting a post deletes its image files (ADR 0063): at once in the request,
and by the five-minute job when storage did not answer. The Media row's keys
are the "still to delete" marker, so they go only once the files have. The row
stays, because the upload rate limit counts rows."""

from __future__ import annotations

from datetime import UTC, date, datetime
from types import SimpleNamespace

import boto3
import pytest
from botocore.exceptions import EndpointConnectionError
from moto import mock_aws
from sqlalchemy import select

from app.db import Base, make_engine, make_session_factory
from app.media.models import Media, MediaStatus
from app.media.rate_limit import MediaCountRateLimiter
from app.media.service import remove_deleted_post_media
from app.posts.models import Post
from app.users.service import create_user
from tests.clear_tables import clear_tables

QUARANTINE = "test-quarantine"
PUBLIC = "test-public"


@pytest.fixture()
def session_factory(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield make_session_factory(engine)
    clear_tables(engine)
    engine.dispose()


@pytest.fixture()
def s3():
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=QUARANTINE)
        client.create_bucket(Bucket=PUBLIC)
        yield client


def _keys(s3) -> set[str]:
    return {item["Key"] for item in s3.list_objects_v2(Bucket=PUBLIC).get("Contents", [])}


def _with_files(session) -> set[int]:
    """The images whose row still names a file."""
    session.expire_all()
    return set(session.scalars(select(Media.id).where(Media.s3_key_public.is_not(None))))


def _user(session, name: str):
    return create_user(
        session, cognito_sub=f"sub-{name}", username=name, date_of_birth=date(1990, 1, 1)
    )


def _post_with_image(session, s3, author_id: int, *, deleted: bool, uploader_id=None):
    """(post id, media id), with the two public files really in the bucket."""
    post = Post(author_id=author_id, text="look", deleted_at=datetime.now(UTC) if deleted else None)
    session.add(post)
    session.flush()
    media = Media(
        uploader_id=uploader_id or author_id, post_id=post.id, status=MediaStatus.PROCESSED
    )
    session.add(media)
    session.flush()
    media.s3_key_public = f"media/{media.id}/public.jpg"
    media.s3_key_thumbnail = f"media/{media.id}/thumbnail.jpg"
    for key in (media.s3_key_public, media.s3_key_thumbnail):
        s3.put_object(Bucket=PUBLIC, Key=key, Body=b"image")
    session.commit()
    return post.id, media.id


def _remove(session, client, **kwargs) -> bool:
    return remove_deleted_post_media(
        session,
        get_s3_client=lambda: client,
        quarantine_bucket=QUARANTINE,
        public_bucket=PUBLIC,
        **kwargs,
    )


def test_removes_both_files_of_a_deleted_post_and_clears_their_keys(session_factory, s3):
    with session_factory() as session:
        author = _user(session, "gone")
        post_id, media_id = _post_with_image(session, s3, author.id, deleted=True)

        assert _remove(session, s3, post_id=post_id) is True

    assert _keys(s3) == set()
    with session_factory() as session:
        media = session.get(Media, media_id)
        assert (media.s3_key_public, media.s3_key_thumbnail) == (None, None)
        assert session.get(Post, post_id) is not None


def test_a_deleted_image_still_counts_against_the_upload_limit(session_factory, s3):
    with session_factory() as session:
        author = _user(session, "limit")
        _post_with_image(session, s3, author.id, deleted=True)
        limiter = MediaCountRateLimiter(session, per_minute=1, per_hour=1)
        before = limiter.is_allowed(author.id)

        _remove(session, s3)

        assert before is False
        assert limiter.is_allowed(author.id) is False


def test_leaves_the_image_of_a_post_that_is_not_deleted(session_factory, s3):
    with session_factory() as session:
        author = _user(session, "live")
        post_id, media_id = _post_with_image(session, s3, author.id, deleted=False)

        assert _remove(session, s3, post_id=post_id) is True
        assert _remove(session, s3) is True

        assert _with_files(session) == {media_id}
    assert len(_keys(s3)) == 2


def test_names_one_post_only_when_asked_and_every_deleted_post_otherwise(session_factory, s3):
    with session_factory() as session:
        author = _user(session, "two")
        first, _ = _post_with_image(session, s3, author.id, deleted=True)
        _, second_media = _post_with_image(session, s3, author.id, deleted=True)

        _remove(session, s3, post_id=first)
        assert _with_files(session) == {second_media}

        _remove(session, s3)
        assert _with_files(session) == set()
    assert _keys(s3) == set()


def test_never_removes_an_image_someone_else_uploaded(session_factory, s3):
    with session_factory() as session:
        author = _user(session, "taker")
        victim = _user(session, "victim")
        _, media_id = _post_with_image(session, s3, author.id, deleted=True, uploader_id=victim.id)

        assert _remove(session, s3) is True

        assert _with_files(session) == {media_id}
    assert len(_keys(s3)) == 2


def test_keeps_an_image_that_is_also_a_profile_picture(session_factory, s3):
    with session_factory() as session:
        author = _user(session, "face")
        _, media_id = _post_with_image(session, s3, author.id, deleted=True)
        author.profile_picture_media_id = media_id
        session.commit()

        assert _remove(session, s3) is True
        assert _with_files(session) == {media_id}
        assert len(_keys(s3)) == 2

        author.profile_picture_media_id = None
        session.commit()
        _remove(session, s3)
        assert _with_files(session) == set()
    assert _keys(s3) == set()


def test_an_unreachable_bucket_keeps_the_row_and_the_next_run_finishes(session_factory, s3):
    def unreachable(**_kwargs):
        raise EndpointConnectionError(endpoint_url="https://s3")

    with session_factory() as session:
        author = _user(session, "retry")
        _, media_id = _post_with_image(session, s3, author.id, deleted=True)

        assert _remove(session, SimpleNamespace(delete_objects=unreachable)) is False
        assert _with_files(session) == {media_id}

        assert _remove(session, s3) is True
        assert _with_files(session) == set()
    assert _keys(s3) == set()


def test_a_file_storage_refused_keeps_only_its_own_row(session_factory, s3):
    with session_factory() as session:
        author = _user(session, "partial")
        _, refused = _post_with_image(session, s3, author.id, deleted=True)
        _post_with_image(session, s3, author.id, deleted=True)
        refused_key = f"media/{refused}/public.jpg"

        def partly(*, Bucket, Delete):
            kept = [item for item in Delete["Objects"] if item["Key"] != refused_key]
            s3.delete_objects(Bucket=Bucket, Delete={"Objects": kept})
            if len(kept) == len(Delete["Objects"]):
                return {}
            return {"Errors": [{"Key": refused_key, "Code": "AccessDenied"}]}

        assert _remove(session, SimpleNamespace(delete_objects=partly)) is False
        assert _with_files(session) == {refused}
    assert _keys(s3) == {refused_key}


def test_builds_no_client_when_there_is_nothing_to_remove(session_factory):
    def never():
        raise AssertionError("a post without an image needs no storage client")

    with session_factory() as session:
        assert remove_deleted_post_media(
            session, get_s3_client=never, quarantine_bucket=QUARANTINE, public_bucket=PUBLIC
        )


def test_one_run_is_bounded(session_factory, s3):
    with session_factory() as session:
        author = _user(session, "many")
        for _ in range(3):
            _post_with_image(session, s3, author.id, deleted=True)

        _remove(session, s3, limit=2)
        assert len(_with_files(session)) == 1

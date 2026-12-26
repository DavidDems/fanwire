"""Brief 52 deliverable 5, decision 2 (ADR 0055): a like on a post notifies the
post's author, for the post's first 10 likes only. In-app only.

The consumer branch for the PostLiked event: recipient is the post's author,
actor the liker, reference_id the liked post's id. Nothing is created for a
self-like, a missing or deleted post, a missing liker or author, a pair already
notified (a re-like, or a redelivered event) or a post that already has 10 like
notifications (cleared ones count). Every app.notifications import sits inside
the test that needs it, so a missing symbol fails one test, not collection.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import func, select

from app.db import Base, make_engine, make_session_factory
from app.posts.models import Post
from app.users.models import User
from tests.clear_tables import clear_tables

CAP = 10


@pytest.fixture()
def session_factory(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield make_session_factory(engine)
    clear_tables(engine)
    engine.dispose()


def _make_user(session, username: str) -> User:
    user = User(
        cognito_sub=f"sub-like-{username}", username=username, date_of_birth=date(1990, 1, 1)
    )
    session.add(user)
    session.commit()
    return user


def _make_post(session, author: User, **overrides) -> Post:
    post = Post(author_id=author.id, text="a likeable post", **overrides)
    session.add(post)
    session.commit()
    return post


def _liked(post_id: int, liker_id: int) -> dict:
    return {"post_id": post_id, "liker_user_id": liker_id}


def _handle(session, detail, sender=None):
    from app.notifications.consumer import handle_domain_event
    from app.notifications.email import RecordingEmailSender

    return handle_domain_event(
        session,
        event_name="PostLiked",
        detail=detail,
        email_sender=sender or RecordingEmailSender(),
    )


def _like_rows(session_factory):
    from app.notifications.models import Notification, NotificationType

    with session_factory() as session:
        return session.scalars(
            select(Notification)
            .where(Notification.type == NotificationType.LIKE)
            .order_by(Notification.id)
        ).all()


def test_a_like_notifies_the_posts_author(session_factory):
    from app.notifications.models import NotificationType

    with session_factory() as session:
        author = _make_user(session, "author")
        liker = _make_user(session, "liker")
        post = _make_post(session, author)

        notification = _handle(session, _liked(post.id, liker.id))

        assert notification is not None
        assert notification.type is NotificationType.LIKE
        assert notification.recipient_user_id == author.id
        assert notification.actor_user_id == liker.id
        assert notification.reference_id == post.id
        assert notification.cleared_at is None
        assert notification.picks is None
        assert notification.picks_day is None
    assert len(_like_rows(session_factory)) == 1


def test_a_like_is_in_app_only_no_email(session_factory):
    from app.notifications.email import RecordingEmailSender

    sender = RecordingEmailSender()
    with session_factory() as session:
        author = _make_user(session, "author")
        liker = _make_user(session, "liker")
        post = _make_post(session, author)

        assert _handle(session, _liked(post.id, liker.id), sender) is not None

    assert sender.sent == []


def test_the_eleventh_like_does_not_notify(session_factory):
    with session_factory() as session:
        author = _make_user(session, "author")
        post = _make_post(session, author)
        likers = [_make_user(session, f"liker{n}") for n in range(CAP + 1)]

        results = [_handle(session, _liked(post.id, liker.id)) for liker in likers]

        assert [r is not None for r in results] == [True] * CAP + [False]
    assert len(_like_rows(session_factory)) == CAP


def test_the_cap_is_per_post(session_factory):
    with session_factory() as session:
        author = _make_user(session, "author")
        first = _make_post(session, author)
        second = _make_post(session, author)
        likers = [_make_user(session, f"liker{n}") for n in range(CAP)]
        for liker in likers:
            _handle(session, _liked(first.id, liker.id))

        assert _handle(session, _liked(second.id, likers[0].id)) is not None


def test_cleared_like_notifications_still_count_toward_the_cap(session_factory):
    """Clearing is the recipient's soft delete; it must not free a slot, or an
    author could clear and be notified of an unbounded number of likes."""
    from app.notifications.models import Notification

    with session_factory() as session:
        author = _make_user(session, "author")
        post = _make_post(session, author)
        likers = [_make_user(session, f"liker{n}") for n in range(CAP + 1)]
        for liker in likers[:CAP]:
            _handle(session, _liked(post.id, liker.id))
        for row in session.scalars(select(Notification)).all():
            row.cleared_at = datetime.now(UTC)
        session.commit()

        assert _handle(session, _liked(post.id, likers[CAP].id)) is None


def test_a_re_like_never_notifies_again(session_factory):
    """Unlike then like again publishes a second PostLiked for the same pair."""
    with session_factory() as session:
        author = _make_user(session, "author")
        liker = _make_user(session, "liker")
        post = _make_post(session, author)

        assert _handle(session, _liked(post.id, liker.id)) is not None
        assert _handle(session, _liked(post.id, liker.id)) is None

    assert len(_like_rows(session_factory)) == 1


def test_a_re_like_after_the_author_cleared_stays_cleared(session_factory):
    from app.notifications.models import Notification

    with session_factory() as session:
        author = _make_user(session, "author")
        liker = _make_user(session, "liker")
        post = _make_post(session, author)
        _handle(session, _liked(post.id, liker.id))
        row = session.scalars(select(Notification)).one()
        row.cleared_at = datetime.now(UTC)
        session.commit()

        assert _handle(session, _liked(post.id, liker.id)) is None

    rows = _like_rows(session_factory)
    assert len(rows) == 1
    assert rows[0].cleared_at is not None


def test_a_redelivered_event_does_not_duplicate(session_factory):
    detail = None
    with session_factory() as session:
        author = _make_user(session, "author")
        liker = _make_user(session, "liker")
        post = _make_post(session, author)
        detail = {**_liked(post.id, liker.id), "published_at": "2027-01-15T00:00:00+00:00"}

        for _ in range(3):
            _handle(session, detail)

    assert len(_like_rows(session_factory)) == 1


def test_a_like_of_your_own_post_is_silent(session_factory):
    with session_factory() as session:
        author = _make_user(session, "author")
        post = _make_post(session, author)

        assert _handle(session, _liked(post.id, author.id)) is None

    assert _like_rows(session_factory) == []


def test_a_like_of_a_deleted_post_is_silent(session_factory):
    with session_factory() as session:
        author = _make_user(session, "author")
        liker = _make_user(session, "liker")
        post = _make_post(session, author, deleted_at=datetime.now(UTC))

        assert _handle(session, _liked(post.id, liker.id)) is None

    assert _like_rows(session_factory) == []


def test_a_like_of_a_missing_post_is_a_no_op(session_factory):
    with session_factory() as session:
        liker = _make_user(session, "liker")

        assert _handle(session, _liked(999_000_000, liker.id)) is None

    assert _like_rows(session_factory) == []


def test_a_post_whose_author_is_gone_is_silent(session_factory):
    with session_factory() as session:
        author = _make_user(session, "author")
        liker = _make_user(session, "liker")
        post = _make_post(session, author)
        post.author_id = None
        post.deleted_at = datetime.now(UTC)
        session.commit()

        assert _handle(session, _liked(post.id, liker.id)) is None

    assert _like_rows(session_factory) == []


def test_a_liker_who_no_longer_exists_is_silent(session_factory):
    with session_factory() as session:
        author = _make_user(session, "author")
        post = _make_post(session, author)

        assert _handle(session, _liked(post.id, 999_000_000)) is None

    assert _like_rows(session_factory) == []


@pytest.mark.parametrize("missing", ["post_id", "liker_user_id"])
def test_a_malformed_event_still_fails(session_factory, missing):
    with session_factory() as session:
        author = _make_user(session, "author")
        liker = _make_user(session, "liker")
        post = _make_post(session, author)
        detail = _liked(post.id, liker.id)
        del detail[missing]

        with pytest.raises(KeyError):
            _handle(session, detail)


def test_a_like_row_never_clashes_with_other_types_on_one_pair(session_factory):
    """A follow's reference_id is the actor's id; a like's is a post id. Rows of
    both types for one (recipient, actor) pair coexist."""
    from app.notifications.consumer import handle_domain_event
    from app.notifications.email import RecordingEmailSender
    from app.notifications.models import Notification

    with session_factory() as session:
        author = _make_user(session, "author")
        liker = _make_user(session, "liker")
        post = _make_post(session, author)
        handle_domain_event(
            session,
            event_name="UserFollowed",
            detail={"follower_user_id": liker.id, "followed_user_id": author.id},
            email_sender=RecordingEmailSender(),
        )

        assert _handle(session, _liked(post.id, liker.id)) is not None
        total = session.scalar(select(func.count()).select_from(Notification))

    assert total == 2


def test_notification_out_serialises_the_like_type(session_factory):
    from app.notifications.schemas import NotificationOut

    with session_factory() as session:
        author = _make_user(session, "author")
        liker = _make_user(session, "liker")
        post = _make_post(session, author)
        notification = _handle(session, _liked(post.id, liker.id))

        body = json.loads(NotificationOut.model_validate(notification).model_dump_json())

    assert body["type"] == "like"
    assert body["reference_id"] == post.id
    assert body["picks"] is None


def test_the_openapi_schema_lists_like():
    from app.notifications.schemas import NotificationOut

    schema = NotificationOut.model_json_schema()
    type_schema = schema["$defs"]["NotificationType"]

    assert "like" in type_schema["enum"]

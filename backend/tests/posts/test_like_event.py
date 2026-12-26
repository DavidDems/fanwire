"""Brief 52 deliverable 5, decision 2 (ADR 0055): liking a post publishes
PostLiked on the PostEventBus, but only for the post's first 10 likes.

The producer sends the event only when this like's rank, by (created_at,
user_id), is 10 or less, so a popular post puts nothing on the bus after its
tenth like. The consumer still enforces the cap and the one-per-pair rule
(tests/notifications/test_like_notification.py), because an unlike frees a
rank. like_post takes the bus, like report_post and follow.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.db import Base, make_engine, make_session_factory
from app.dependencies import get_event_bus, get_session
from app.eventbus import InMemoryEventPublisher, PostEventBus
from app.posts.models import Post, PostLike
from app.posts.routes import router
from app.posts.service import (
    AlreadyLikedError,
    PostNotFoundError,
    like_post,
    unlike_post,
)
from app.users.dependencies import get_current_user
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


@pytest.fixture()
def publisher():
    return InMemoryEventPublisher()


@pytest.fixture()
def bus(publisher):
    return PostEventBus(publisher)


def _make_user(session, username: str) -> User:
    user = User(
        cognito_sub=f"sub-likeev-{username}", username=username, date_of_birth=date(1990, 1, 1)
    )
    session.add(user)
    session.commit()
    return user


def _make_post(session, author: User, **overrides) -> Post:
    post = Post(author_id=author.id, text="a likeable post", **overrides)
    session.add(post)
    session.commit()
    return post


def _liked_events(publisher):
    return [e for e in publisher.published if e.name == "PostLiked"]


def test_the_event_name_is_post_liked():
    from app.posts.service import POST_LIKED

    assert POST_LIKED == "PostLiked"


def test_a_like_publishes_post_liked(session_factory, publisher, bus):
    with session_factory() as session:
        author = _make_user(session, "author")
        liker = _make_user(session, "liker")
        post = _make_post(session, author)

        like_post(session, bus, user_id=liker.id, post_id=post.id)

        events = _liked_events(publisher)
        assert len(events) == 1
        assert events[0].detail["post_id"] == post.id
        assert events[0].detail["liker_user_id"] == liker.id
        assert "published_at" in events[0].detail


def test_the_tenth_like_publishes_and_the_eleventh_does_not(session_factory, publisher, bus):
    with session_factory() as session:
        author = _make_user(session, "author")
        post = _make_post(session, author)
        likers = [_make_user(session, f"liker{n}") for n in range(CAP + 1)]

        for liker in likers:
            like_post(session, bus, user_id=liker.id, post_id=post.id)

        published = [e.detail["liker_user_id"] for e in _liked_events(publisher)]
        assert published == [liker.id for liker in likers[:CAP]]


def test_a_like_after_an_unlike_frees_a_rank(session_factory, publisher, bus):
    """Ranks are by the likes that exist, so the 11th liker publishes once an
    early liker has unliked; the consumer's cap decides whether it notifies."""
    with session_factory() as session:
        author = _make_user(session, "author")
        post = _make_post(session, author)
        likers = [_make_user(session, f"liker{n}") for n in range(CAP + 1)]
        for liker in likers[:CAP]:
            like_post(session, bus, user_id=liker.id, post_id=post.id)
        unlike_post(session, user_id=likers[0].id, post_id=post.id)

        like_post(session, bus, user_id=likers[CAP].id, post_id=post.id)

        assert _liked_events(publisher)[-1].detail["liker_user_id"] == likers[CAP].id


def test_a_re_like_publishes_again(session_factory, publisher, bus):
    """The producer does not remember; the consumer's one-per-pair rule does."""
    with session_factory() as session:
        author = _make_user(session, "author")
        liker = _make_user(session, "liker")
        post = _make_post(session, author)

        like_post(session, bus, user_id=liker.id, post_id=post.id)
        unlike_post(session, user_id=liker.id, post_id=post.id)
        like_post(session, bus, user_id=liker.id, post_id=post.id)

        assert len(_liked_events(publisher)) == 2


def test_a_duplicate_like_publishes_nothing(session_factory, publisher, bus):
    with session_factory() as session:
        author = _make_user(session, "author")
        liker = _make_user(session, "liker")
        post = _make_post(session, author)
        like_post(session, bus, user_id=liker.id, post_id=post.id)

        with pytest.raises(AlreadyLikedError):
            like_post(session, bus, user_id=liker.id, post_id=post.id)

        assert len(_liked_events(publisher)) == 1


def test_a_like_of_a_deleted_post_publishes_nothing(session_factory, publisher, bus):
    with session_factory() as session:
        author = _make_user(session, "author")
        liker = _make_user(session, "liker")
        post = _make_post(session, author, deleted_at=datetime.now(UTC))

        with pytest.raises(PostNotFoundError):
            like_post(session, bus, user_id=liker.id, post_id=post.id)

        assert _liked_events(publisher) == []
        assert session.query(PostLike).count() == 0


def test_unliking_publishes_nothing(session_factory, publisher, bus):
    with session_factory() as session:
        author = _make_user(session, "author")
        liker = _make_user(session, "liker")
        post = _make_post(session, author)
        like_post(session, bus, user_id=liker.id, post_id=post.id)
        before = len(publisher.published)

        unlike_post(session, user_id=liker.id, post_id=post.id)

        assert len(publisher.published) == before


def test_the_like_route_publishes_post_liked(session_factory, publisher, bus):
    app = FastAPI()
    app.include_router(router)

    def _session():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    with session_factory() as session:
        author = _make_user(session, "author")
        liker = _make_user(session, "liker")
        post = _make_post(session, author)
        post_id, liker_id = post.id, liker.id
        session.expunge_all()
    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_event_bus] = lambda: bus
    with session_factory() as session:
        app.dependency_overrides[get_current_user] = lambda: session.get(User, liker_id)

        response = TestClient(app).post(f"/posts/{post_id}/like")

    assert response.status_code == 204
    events = _liked_events(publisher)
    assert [e.detail["post_id"] for e in events] == [post_id]
    assert events[0].detail["liker_user_id"] == liker_id

"""GET /feed/user/{user_id}: one author's posts, for their profile.

A profile showed "No posts yet." for everyone because no route answered with
one user's posts. This is that read: the same selection the feed makes of an
author (query_feed_posts with author_ids={user_id}), assembled into the same
PostView shape, paged by `before_id` exactly as GET /feed is. Readable signed
out, as the profile itself is.

Fixtures and helpers are test_routes.py's: the same throwaway app with only
the feed router, the same session overrides.
"""

from __future__ import annotations

from datetime import UTC, datetime

from tests.feed.test_routes import (  # noqa: F401 -- pytest fixtures
    _as_viewer,
    _make_post,
    _make_user,
    app,
    client,
    session_factory,
)


def test_user_posts_returns_only_that_authors_posts_newest_first(client, session_factory):
    with session_factory() as session:
        author = _make_user(session, username="profile_author")
        other = _make_user(session, username="profile_other")
        first = _make_post(session, author, text="first")
        _make_post(session, other, text="someone else")
        second = _make_post(session, author, text="second")

    response = client.get(f"/feed/user/{author.id}")

    assert response.status_code == 200
    body = response.json()
    assert [item["id"] for item in body["items"]] == [second.id, first.id]
    assert body["next_before_id"] is None


def test_user_posts_does_not_depend_on_the_viewer_following_the_author(
    app, client, session_factory
):
    with session_factory() as session:
        viewer = _make_user(session, username="profile_viewer")
        author = _make_user(session, username="profile_unfollowed")
        post = _make_post(session, author, text="visible to anyone")
    _as_viewer(app, viewer)

    response = client.get(f"/feed/user/{author.id}")

    assert response.status_code == 200
    assert [item["id"] for item in response.json()["items"]] == [post.id]


def test_user_posts_marks_the_viewers_own_like(app, client, session_factory):
    from app.posts.models import PostLike

    with session_factory() as session:
        viewer = _make_user(session, username="profile_liker")
        author = _make_user(session, username="profile_liked_author")
        post = _make_post(session, author, text="liked")
        session.add(PostLike(user_id=viewer.id, post_id=post.id))
        session.commit()
    _as_viewer(app, viewer)

    item = client.get(f"/feed/user/{author.id}").json()["items"][0]

    assert item["liked_by_viewer"] is True
    assert item["like_count"] == 1


def test_user_posts_leaves_out_deleted_posts_and_unliked_replies(client, session_factory):
    with session_factory() as session:
        author = _make_user(session, username="profile_hidden_author")
        kept = _make_post(session, author, text="kept")
        _make_post(session, author, text="deleted", deleted_at=datetime.now(UTC))
        _make_post(session, author, text="a reply", is_reply=True, parent_post_id=kept.id)

    response = client.get(f"/feed/user/{author.id}")

    assert [item["id"] for item in response.json()["items"]] == [kept.id]


def test_user_posts_of_a_deactivated_author_is_empty(client, session_factory):
    with session_factory() as session:
        author = _make_user(session, username="profile_gone_author")
        _make_post(session, author, text="hidden with its author")
        author.deleted_at = datetime.now(UTC)
        session.commit()

    response = client.get(f"/feed/user/{author.id}")

    assert response.status_code == 200
    assert response.json()["items"] == []


def test_user_posts_paginates_with_before_id(client, session_factory):
    with session_factory() as session:
        author = _make_user(session, username="profile_pager")
        first = _make_post(session, author, text="first")
        second = _make_post(session, author, text="second")
        third = _make_post(session, author, text="third")

    page1 = client.get(f"/feed/user/{author.id}", params={"limit": 2}).json()
    assert [item["id"] for item in page1["items"]] == [third.id, second.id]
    assert page1["next_before_id"] == second.id

    page2 = client.get(
        f"/feed/user/{author.id}", params={"limit": 2, "before_id": page1["next_before_id"]}
    ).json()
    assert [item["id"] for item in page2["items"]] == [first.id]
    assert page2["next_before_id"] is None


def test_user_posts_limit_over_max_returns_422(client):
    assert client.get("/feed/user/1", params={"limit": 51}).status_code == 422

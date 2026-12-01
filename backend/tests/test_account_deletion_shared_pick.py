"""POSTS-011: deleting an account that shared a pick (ADR 0046 items 4 and 7).

app.account_deletion._cleanup runs remove_account_posts before
remove_account_predictions. A shared pick's post that another user's reply
depends on is kept as a tombstone, and app.posts.service.remove_account_posts
nulls its linked_pick_id with every other linked_* column, so the tombstone
rule stays in one place (ON DELETE SET NULL would cover it too, which is why
the service is also checked on its own, before any pick is deleted).

The end-to-end cases run tests/conftest.py's lifecycle_case: the real
deletion path against Postgres, the external systems faked. Written before
posts.linked_pick_id exists.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import func, select

from app.events.models import Team
from app.posts.models import Post
from app.posts.service import remove_account_posts
from app.predictions.models import Pick
from app.users.models import User


def _shared_pick(factory, owner_id: int, other_id: int, *, with_reply: bool) -> dict:
    """The owner's pick, the owner's post sharing it, and -- when asked --
    the other user's reply to that post."""
    with factory() as session:
        team = Team(
            nba_team_id=1610612738,
            name="Celtics",
            abbreviation="BOS",
            conference="East",
            division="Atlantic",
        )
        session.add(team)
        session.flush()
        pick = Pick(
            user_id=owner_id,
            nba_game_id=22600901,
            season="2026-27",
            game_date=date(2027, 1, 15),
            picked_side="home",
            picked_team_id=team.id,
            points_if_correct=12,
            status="won",
        )
        session.add(pick)
        session.flush()
        post = Post(author_id=owner_id, text="called it", linked_pick_id=pick.id)
        session.add(post)
        session.flush()
        reply_id = None
        if with_reply:
            reply = Post(
                author_id=other_id, text="nice call", is_reply=True, parent_post_id=post.id
            )
            session.add(reply)
            session.flush()
            reply_id = reply.id
        session.commit()
        return {"pick": pick.id, "post": post.id, "reply": reply_id}


def _picks_of(session, user_id: int) -> int:
    return session.scalar(select(func.count()).select_from(Pick).where(Pick.user_id == user_id))


def test_deleting_an_account_that_shared_a_pick_completes(lifecycle_case):
    case = lifecycle_case
    owner = case.seed("sharer", with_media=False)
    other = case.seed("bystander", with_media=False)
    seeded = _shared_pick(case.factory, owner.user_id, other.user_id, with_reply=False)

    case.delete(owner.sub)

    assert case.operation(owner.sub).status == "completed"
    with case.factory() as session:
        assert session.get(User, owner.user_id) is None
        assert _picks_of(session, owner.user_id) == 0
        assert session.get(Pick, seeded["pick"]) is None
        assert session.get(Post, seeded["post"]) is None


def test_deleting_an_account_whose_shared_pick_has_a_reply_keeps_a_tombstone(lifecycle_case):
    case = lifecycle_case
    owner = case.seed("sharer", with_media=False)
    other = case.seed("replier", with_media=False)
    seeded = _shared_pick(case.factory, owner.user_id, other.user_id, with_reply=True)

    case.delete(owner.sub)

    assert case.operation(owner.sub).status == "completed"
    with case.factory() as session:
        assert session.get(User, owner.user_id) is None
        assert _picks_of(session, owner.user_id) == 0
        tombstone = session.get(Post, seeded["post"])
        assert tombstone is not None
        assert tombstone.author_id is None
        assert tombstone.text is None
        assert tombstone.linked_pick_id is None
        reply = session.get(Post, seeded["reply"])
        assert reply is not None
        assert (reply.author_id, reply.text, reply.is_reply, reply.parent_post_id) == (
            other.user_id,
            "nice call",
            True,
            seeded["post"],
        )


def test_remove_account_posts_nulls_the_tombstones_linked_pick_id_itself(lifecycle_case):
    case = lifecycle_case
    owner = case.seed("sharer", with_media=False)
    other = case.seed("replier", with_media=False)
    seeded = _shared_pick(case.factory, owner.user_id, other.user_id, with_reply=True)

    with case.factory() as session:
        remove_account_posts(session, owner.user_id, [seeded["post"]])
        session.commit()

    with case.factory() as session:
        # The pick is still there: the null is the service's, not SET NULL's.
        assert session.get(Pick, seeded["pick"]) is not None
        tombstone = session.get(Post, seeded["post"])
        assert tombstone is not None
        assert tombstone.author_id is None
        assert tombstone.linked_pick_id is None
        assert session.get(Post, seeded["reply"]) is not None

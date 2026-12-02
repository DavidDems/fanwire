"""POSTS-011: a post with a pick link on the read side. PostView's
`data_link` is {"type": "pick", "ref_id": n, "scope": null} and its
`data_link_preview` is app.feed.views.PickPreviewView: type "pick" plus
every field of app.predictions.service.PickPreview, teams as nested
{id, name, abbreviation} (or null). _Previews gathers the pass's pick ids,
reposted originals' included, and calls pick_previews once, and not at all
when there are none. The preview is live: after settlement marks the pick
won, the same post shows status "won" with no change to the post.

Spec: .ai/tasks/POSTS-011/task.json. The schema and the fixed database
clock are tests/predictions/support.py's (settlement.run reads now()); the
reads use the normal engine, settlement the clock engine. Written before
the pick link exists.
"""

from __future__ import annotations

import dataclasses
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import text

import app.feed.views as feed_views
from app.db import make_session_factory
from app.dependencies import get_settings
from app.posts.data_link import DataLink
from app.posts.models import Post
from app.predictions import service as predictions_service
from app.predictions import settlement
from tests.feed.data_link_support import make_user, publish, read_client
from tests.predictions import db_clock, support

GAME = 22_600_701
STARTS = datetime(2027, 1, 15, 19, 30)  # naive US Eastern: 2027-01-16T00:30Z, the lock
LOCK = datetime(2027, 1, 16, 0, 30, tzinfo=UTC)
CREATED = LOCK - timedelta(days=2)
AFTER = LOCK + timedelta(hours=3)


@pytest.fixture(scope="module")
def db(postgres_url):
    db = support.create_timed_schema(postgres_url)
    yield db
    support.drop_schema(db)


@pytest.fixture()
def world(db, postgres_url, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    monkeypatch.delenv("PREDICTION_VOID_AFTER_HOURS", raising=False)
    get_settings.cache_clear()
    support.reset(db.engine)  # TRUNCATE ... users CASCADE empties posts too
    home, away = support.add_teams(db.engine)
    factory = make_session_factory(db.engine)
    with factory() as session:
        sharer = make_user(session, "pick_sharer")
        reader = make_user(session, "pick_reader")
        sharer_id, reader_id = sharer.id, reader.id
    yield SimpleNamespace(
        engine=db.engine,
        clock=db.clock,
        factory=factory,
        home=home,
        away=away,
        sharer=sharer_id,
        reader=reader_id,
        client=read_client(factory),
    )
    get_settings.cache_clear()


def _pick(world, game: int = GAME, *, side: str = "home", status: str = "open") -> int:
    return support.add_pick(
        world.engine,
        user_id=world.sharer,
        nba_game_id=game,
        team_id=world.home if side == "home" else world.away,
        updated_at=CREATED,
        side=side,
        status=status,
        season="2026-27",
        game_date=date(2027, 1, 15),
    )


def _share(world, pick_id: int, **fields) -> int:
    with world.factory() as session:
        return publish(
            session,
            world.sharer,
            text=fields.pop("text", "my pick"),
            link=DataLink(type="pick", ref_id=pick_id),  # type: ignore[arg-type]
            **fields,
        )


def _feed_view(world, post_id: int) -> dict:
    response = world.client.get("/feed", params={"limit": 20})
    assert response.status_code == 200, response.text
    [view] = [item for item in response.json()["items"] if item["id"] == post_id]
    return view


def _expected_preview(world, pick_id: int) -> dict:
    """PickPreview's fields as JSON, read from predictions/' own function."""
    with world.factory() as session:
        preview = predictions_service.pick_previews(session, [pick_id])[pick_id]
    expected = dataclasses.asdict(preview)
    expected["game_date"] = preview.game_date.isoformat()
    return {"type": "pick", **expected}


def test_get_feed_shows_the_pick_link_and_its_preview(world):
    support.add_scheduled(world.engine, GAME, STARTS, home=world.home, away=world.away)
    pick_id = _pick(world, side="away")
    post_id = _share(world, pick_id)

    view = _feed_view(world, post_id)

    assert view["data_link"] == {"type": "pick", "ref_id": pick_id, "scope": None}
    assert view["data_link_preview"] == {
        "type": "pick",
        "pick_id": pick_id,
        "user_id": world.sharer,
        "nba_game_id": GAME,
        "season": "2026-27",
        "game_date": "2027-01-15",
        "picked_side": "away",
        "picked_team_id": world.away,
        "home_team": {"id": world.home, "name": "Celtics", "abbreviation": "BOS"},
        "away_team": {"id": world.away, "name": "Knicks", "abbreviation": "NYK"},
        "points_if_correct": 10,
        "status": "open",
    }
    assert view["data_link_preview"] == _expected_preview(world, pick_id)


def test_a_pick_on_a_game_events_does_not_know_has_null_teams(world):
    pick_id = _pick(world, game=22_600_799)
    post_id = _share(world, pick_id)

    preview = _feed_view(world, post_id)["data_link_preview"]

    assert preview["type"] == "pick"
    assert preview["home_team"] is None
    assert preview["away_team"] is None


def test_a_plain_repost_carries_the_originals_pick_preview(world):
    support.add_scheduled(world.engine, GAME, STARTS, home=world.home, away=world.away)
    pick_id = _pick(world)
    original = _share(world, pick_id)
    with world.factory() as session:
        repost = publish(session, world.reader, is_repost=True, original_post_id=original)

    view = _feed_view(world, repost)

    assert view["data_link"] is None
    assert view["reposted_post"]["data_link"] == {"type": "pick", "ref_id": pick_id, "scope": None}
    assert view["reposted_post"]["data_link_preview"] == _expected_preview(world, pick_id)


def test_the_preview_follows_settlement_without_a_post_change(world):
    support.add_scheduled(world.engine, GAME, STARTS, home=world.home, away=world.away)
    pick_id = _pick(world, side="home")
    post_id = _share(world, pick_id)
    assert _feed_view(world, post_id)["data_link_preview"]["status"] == "open"
    with world.engine.connect() as conn:
        before = conn.execute(text("SELECT * FROM posts WHERE id = :id"), {"id": post_id}).one()

    support.add_result(
        world.engine,
        GAME,
        STARTS,
        home=world.home,
        away=world.away,
        home_score=110,
        away_score=101,
    )
    db_clock.set_clock(world.engine, AFTER)
    with make_session_factory(world.clock)() as session:
        settlement.run(session)
        session.commit()
    assert support.pick_state(world.engine, pick_id).status == "won"

    view = _feed_view(world, post_id)

    assert view["data_link"] == {"type": "pick", "ref_id": pick_id, "scope": None}
    assert view["data_link_preview"]["status"] == "won"
    with world.engine.connect() as conn:
        after = conn.execute(text("SELECT * FROM posts WHERE id = :id"), {"id": post_id}).one()
    assert after == before


# ---------------------------------------------------- one pick_previews call


class _CallSpy:
    """Wraps the real pick_previews and records each call's ids. Installed
    on app.predictions.service and on app.feed.views (whichever the views
    module looks the name up on)."""

    def __init__(self) -> None:
        self.calls: list[set[int]] = []
        self.real = getattr(predictions_service, "pick_previews", None)

    def __call__(self, session, pick_ids):
        self.calls.append(set(pick_ids))
        assert self.real is not None, "app.predictions.service has no pick_previews"
        return self.real(session, pick_ids)


@pytest.fixture()
def calls(monkeypatch):
    spy = _CallSpy()
    monkeypatch.setattr(predictions_service, "pick_previews", spy, raising=False)
    monkeypatch.setattr(feed_views, "pick_previews", spy, raising=False)
    return spy


def test_a_page_calls_pick_previews_once_with_every_pick_reposted_originals_included(world, calls):
    picks = [_pick(world, game=22_600_710 + i) for i in range(3)]
    original = _share(world, picks[0])
    for pick_id in picks[1:]:
        _share(world, pick_id)
    with world.factory() as session:
        publish(session, world.reader, is_repost=True, original_post_id=original)
        publish(session, world.reader, text="no link")

    response = world.client.get("/feed", params={"limit": 20})

    assert response.status_code == 200, response.text
    assert calls.calls == [set(picks)]


def test_a_page_without_pick_links_never_calls_pick_previews(world, calls):
    with world.factory() as session:
        original = publish(session, world.reader, text="no link")
        publish(session, world.sharer, is_repost=True, original_post_id=original)
        publish(session, world.sharer, text="quote", is_repost=True, original_post_id=original)

    response = world.client.get("/feed", params={"limit": 20})

    assert response.status_code == 200, response.text
    assert len(response.json()["items"]) == 3
    assert calls.calls == []


def test_the_post_row_names_the_pick(world):
    # The read side's input, so a view test above cannot pass on a row that
    # forgot the link.
    pick_id = _pick(world)
    post_id = _share(world, pick_id)

    with world.factory() as session:
        assert session.get(Post, post_id).linked_pick_id == pick_id

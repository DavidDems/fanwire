"""Brief 52 decision 8: a picks_settled row carries its game day.

PicksSettled's detail gains `game_day` (an ISO date); the consumer upserts the
row on (recipient, picks_day), so a re-run of a corrected day updates the one
row instead of adding a second. An event with no game_day (published before
this change) becomes a row with picks_day NULL, which the unique index lets
repeat. Every app.notifications import sits inside the test that needs it.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.db import Base, make_engine, make_session_factory
from app.dependencies import get_session
from app.users.models import User
from tests.clear_tables import clear_tables

DAY = date(2027, 1, 15)
NEXT_DAY = date(2027, 1, 16)


@pytest.fixture()
def session_factory(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield make_session_factory(engine)
    clear_tables(engine)
    engine.dispose()


def _make_user(session, username: str) -> User:
    user = User(
        cognito_sub=f"sub-day-{username}", username=username, date_of_birth=date(1990, 1, 1)
    )
    session.add(user)
    session.commit()
    return user


def _detail(user_id, game_day=DAY, *, won=3, lost=1, voided=0, points=30):
    detail = {
        "user_id": user_id,
        "season": "2026-27",
        "won": won,
        "lost": lost,
        "voided": voided,
        "points": points,
        "voided_nba_game_ids": [],
    }
    if game_day is not None:
        detail["game_day"] = game_day.isoformat()
    return detail


def _handle(session, detail):
    from app.notifications.consumer import handle_domain_event
    from app.notifications.email import RecordingEmailSender

    return handle_domain_event(
        session, event_name="PicksSettled", detail=detail, email_sender=RecordingEmailSender()
    )


def _rows(session_factory):
    from app.notifications.models import Notification

    with session_factory() as session:
        return session.scalars(select(Notification).order_by(Notification.picks_day)).all()


def test_the_row_carries_the_game_day(session_factory):
    with session_factory() as session:
        user = _make_user(session, "carries")
        assert _handle(session, _detail(user.id)) is not None

    [row] = _rows(session_factory)
    assert row.picks_day == DAY


def test_two_days_give_two_rows(session_factory):
    with session_factory() as session:
        user = _make_user(session, "two_days")
        _handle(session, _detail(user.id, DAY, won=3, lost=1, points=30))
        _handle(session, _detail(user.id, NEXT_DAY, won=0, lost=2, points=-20))

    first, second = _rows(session_factory)
    assert (first.picks_day, first.picks_won, first.picks_points) == (DAY, 3, 30)
    assert (second.picks_day, second.picks_lost, second.picks_points) == (NEXT_DAY, 2, -20)


def test_a_rerun_of_a_corrected_day_updates_the_same_row(session_factory):
    with session_factory() as session:
        user = _make_user(session, "rerun")
        first = _handle(session, _detail(user.id, DAY, won=3, lost=1, points=30))
        assert first is not None
        first_id = first.id
        second = _handle(session, _detail(user.id, DAY, won=2, lost=2, voided=0, points=10))
        assert second is not None
        assert second.id == first_id

    [row] = _rows(session_factory)
    assert row.id == first_id
    assert (row.picks_won, row.picks_lost, row.picks_voided, row.picks_points) == (2, 2, 0, 10)


def test_a_rerun_brings_a_cleared_row_back(session_factory):
    from app.notifications.models import Notification

    with session_factory() as session:
        user = _make_user(session, "rerun_cleared")
        row = _handle(session, _detail(user.id))
        assert row is not None
        row_id = row.id
        session.get(Notification, row_id).cleared_at = datetime(2027, 1, 16, tzinfo=UTC)
        session.commit()

        _handle(session, _detail(user.id, won=2, lost=2, points=10))

    [row] = _rows(session_factory)
    assert row.id == row_id
    assert row.cleared_at is None


def test_a_rerun_for_another_user_or_day_does_not_touch_the_row(session_factory):
    with session_factory() as session:
        one = _make_user(session, "isolated_one")
        two = _make_user(session, "isolated_two")
        _handle(session, _detail(one.id, DAY, won=3))
        _handle(session, _detail(two.id, DAY, won=5))
        _handle(session, _detail(one.id, NEXT_DAY, won=1))

    assert len(_rows(session_factory)) == 3


def test_an_event_with_no_game_day_makes_a_row_with_no_day(session_factory):
    with session_factory() as session:
        user = _make_user(session, "old_event")
        _handle(session, _detail(user.id, None))
        _handle(session, _detail(user.id, None))

    rows = _rows(session_factory)
    assert [row.picks_day for row in rows] == [None, None]


def test_the_index_refuses_a_second_picks_row_for_one_day(session_factory):
    from app.notifications.models import Notification, NotificationType

    with session_factory() as session:
        user = _make_user(session, "index")
        for _ in range(2):
            session.add(
                Notification(
                    recipient_user_id=user.id,
                    type=NotificationType.PICKS_SETTLED,
                    actor_user_id=user.id,
                    picks_won=1,
                    picks_lost=0,
                    picks_voided=0,
                    picks_points=10,
                    picks_day=DAY,
                )
            )
        with pytest.raises(IntegrityError):
            session.commit()


def test_the_check_refuses_a_day_without_counts(session_factory):
    from app.notifications.models import Notification, NotificationType

    with session_factory() as session:
        user = _make_user(session, "check")
        session.add(
            Notification(
                recipient_user_id=user.id,
                type=NotificationType.PICKS_SETTLED,
                actor_user_id=user.id,
                picks_day=DAY,
            )
        )
        with pytest.raises(IntegrityError, match="ck_notifications_picks_summary"):
            session.commit()


def test_a_non_picks_type_may_repeat_a_null_day(session_factory):
    from app.notifications.models import Notification, NotificationType

    with session_factory() as session:
        recipient = _make_user(session, "follow_recipient")
        actor = _make_user(session, "follow_actor")
        for _ in range(2):
            session.add(
                Notification(
                    recipient_user_id=recipient.id,
                    type=NotificationType.FOLLOW,
                    actor_user_id=actor.id,
                    reference_id=actor.id,
                )
            )
        session.commit()
        assert session.execute(text("SELECT count(*) FROM notifications")).scalar_one() == 2


def _api(session_factory, user):
    from app.notifications.routes import router
    from app.users.dependencies import get_current_user

    application = FastAPI()
    application.include_router(router)

    def _session_override():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    application.dependency_overrides[get_session] = _session_override
    application.dependency_overrides[get_current_user] = lambda: user
    return TestClient(application)


def test_the_list_returns_picks_day_and_null_for_a_pre_change_row(session_factory):
    from app.notifications.models import Notification, NotificationType

    with session_factory() as session:
        me = _make_user(session, "api_me")
        base = datetime(2027, 1, 20, tzinfo=UTC)
        for offset, day in ((0, None), (1, DAY)):
            session.add(
                Notification(
                    recipient_user_id=me.id,
                    type=NotificationType.PICKS_SETTLED,
                    actor_user_id=me.id,
                    picks_won=1,
                    picks_lost=0,
                    picks_voided=0,
                    picks_points=10,
                    picks_day=day,
                    created_at=base.replace(day=20 + offset),
                )
            )
        session.commit()

    response = _api(session_factory, me).get("/notifications")

    assert response.status_code == 200
    assert sorted(item["picks_day"] or "" for item in response.json()) == ["", DAY.isoformat()]

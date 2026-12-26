"""NOTIFICATIONS-003: the picks_settled notification type, per AGENTS.md TDD
workflow. Written before the type exists.

Contract: .ai/tasks/NOTIFICATIONS-003/task.json. PicksSettled's detail is
{user_id, season, won, lost, voided, points, voided_nba_game_ids}
(wiki/CodeContext/Modules/0x09-predictions.md "The result"). The consumer
writes one in-app row for that user: actor = recipient, reference_id null,
the four counts copied, void_nba_game_id only for a lone void, and no email
(wiki/CodeContext/Modules/0x05-notifications.md, ADR 0037). The wording lives
in the frontend; the API returns the numbers as `picks`.

Every app.notifications import sits inside the test that needs it, so a
missing member fails that test rather than the whole module's collection.
"""

from __future__ import annotations

import ast
import json
import logging
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

import app.dependencies as app_dependencies
from app.db import Base, make_engine, make_session_factory
from app.dependencies import get_event_bus, get_session, get_settings
from app.users.models import User
from tests.clear_tables import clear_tables

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_OPENAPI_PATH = _BACKEND_DIR / "openapi.json"
_MISSING_USER_ID = 876_543_219


@pytest.fixture()
def session_factory(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield make_session_factory(engine)
    clear_tables(engine)
    engine.dispose()


def _make_user(session, username: str) -> User:
    user = User(
        cognito_sub=f"sub-picks-{username}", username=username, date_of_birth=date(1990, 1, 1)
    )
    session.add(user)
    session.commit()
    return user


def _detail(user_id, *, won=6, lost=4, voided=0, points=68, voided_nba_game_ids=()):
    return {
        "user_id": user_id,
        "season": 2026,
        "won": won,
        "lost": lost,
        "voided": voided,
        "points": points,
        "voided_nba_game_ids": list(voided_nba_game_ids),
    }


def _picks_row(user_id, **counts):
    from app.notifications.models import Notification, NotificationType

    values = {
        "picks_won": 6,
        "picks_lost": 4,
        "picks_voided": 0,
        "picks_points": 68,
    }
    values.update(counts)
    return Notification(
        recipient_user_id=user_id,
        type=NotificationType.PICKS_SETTLED,
        actor_user_id=user_id,
        reference_id=None,
        **values,
    )


# --- The type and the model ----------------------------------------------------------


def test_the_type_is_picks_settled():
    from app.notifications.models import NotificationType

    assert NotificationType.PICKS_SETTLED.value == "picks_settled"


def test_a_full_picks_row_round_trips(session_factory):
    from app.notifications.models import Notification, NotificationType

    with session_factory() as session:
        user = _make_user(session, "model_full")
        row = _picks_row(user.id, picks_voided=1, void_nba_game_id=22_600_123)
        session.add(row)
        session.commit()
        row_id = row.id

    with session_factory() as session:
        fetched = session.get(Notification, row_id)
        assert fetched.type == NotificationType.PICKS_SETTLED
        assert fetched.reference_id is None
        assert (
            fetched.picks_won,
            fetched.picks_lost,
            fetched.picks_voided,
            fetched.picks_points,
            fetched.void_nba_game_id,
        ) == (6, 4, 1, 68, 22_600_123)


def test_a_follow_row_keeps_every_picks_column_null(session_factory):
    from app.notifications.models import Notification, NotificationType

    with session_factory() as session:
        recipient = _make_user(session, "model_follow_recipient")
        actor = _make_user(session, "model_follow_actor")
        row = Notification(
            recipient_user_id=recipient.id,
            type=NotificationType.FOLLOW,
            actor_user_id=actor.id,
            reference_id=actor.id,
        )
        session.add(row)
        session.commit()

        assert (
            row.picks_won,
            row.picks_lost,
            row.picks_voided,
            row.picks_points,
            row.void_nba_game_id,
        ) == (None, None, None, None, None)


def test_net_points_may_be_negative(session_factory):
    # The CHECK bounds the three counts only (task.json); points is a net.
    with session_factory() as session:
        user = _make_user(session, "model_negative_points")
        session.add(_picks_row(user.id, picks_won=0, picks_lost=3, picks_points=-30))
        session.commit()


@pytest.mark.parametrize(
    "counts",
    [
        pytest.param(
            {"picks_lost": None, "picks_voided": None, "picks_points": None}, id="won-only"
        ),
        pytest.param({"picks_points": None}, id="three-of-four"),
        pytest.param({"picks_won": -1}, id="negative-won"),
        pytest.param({"picks_lost": -1}, id="negative-lost"),
        pytest.param({"picks_voided": -1}, id="negative-voided"),
    ],
)
def test_the_check_refuses_a_partial_or_negative_summary(session_factory, counts):
    with session_factory() as session:
        user = _make_user(session, "model_check_counts")
        session.add(_picks_row(user.id, **counts))
        with pytest.raises(IntegrityError, match="ck_notifications_picks_summary"):
            session.commit()


def test_the_check_refuses_a_void_game_id_without_counts(session_factory):
    from app.notifications.models import Notification, NotificationType

    with session_factory() as session:
        recipient = _make_user(session, "model_void_recipient")
        actor = _make_user(session, "model_void_actor")
        session.add(
            Notification(
                recipient_user_id=recipient.id,
                type=NotificationType.FOLLOW,
                actor_user_id=actor.id,
                reference_id=actor.id,
                void_nba_game_id=22_600_123,
            )
        )
        with pytest.raises(IntegrityError, match="ck_notifications_picks_summary"):
            session.commit()


# --- The consumer --------------------------------------------------------------------


def test_picks_settled_creates_one_row_for_the_user(session_factory):
    from app.notifications.consumer import handle_domain_event
    from app.notifications.email import RecordingEmailSender
    from app.notifications.models import Notification, NotificationType

    with session_factory() as session:
        user = _make_user(session, "consumer_one_row")
        user_id = user.id

        result = handle_domain_event(
            session,
            event_name="PicksSettled",
            detail=_detail(user_id, won=6, lost=4, voided=1, points=68, voided_nba_game_ids=[9]),
            email_sender=RecordingEmailSender(),
        )

    assert result is not None
    with session_factory() as session:
        [row] = session.scalars(select(Notification)).all()
        # The self-notification skip (recipient == actor) does not apply here.
        assert row.type == NotificationType.PICKS_SETTLED
        assert row.recipient_user_id == user_id
        assert row.actor_user_id == user_id
        assert row.reference_id is None
        assert (row.picks_won, row.picks_lost, row.picks_voided, row.picks_points) == (
            6,
            4,
            1,
            68,
        )
        assert row.void_nba_game_id is None
        assert row.cleared_at is None


@pytest.mark.parametrize(
    ("won", "lost", "voided", "void_ids", "expected"),
    [
        pytest.param(0, 0, 1, [22_600_777], 22_600_777, id="lone-void"),
        pytest.param(1, 0, 1, [22_600_777], None, id="void-plus-win"),
        pytest.param(0, 1, 1, [22_600_777], None, id="void-plus-loss"),
        pytest.param(0, 0, 2, [22_600_777, 22_600_778], None, id="two-voids"),
        pytest.param(3, 2, 0, [], None, id="no-voids"),
    ],
)
def test_void_game_id_is_kept_only_for_a_lone_void(
    session_factory, won, lost, voided, void_ids, expected
):
    from app.notifications.consumer import handle_domain_event
    from app.notifications.email import RecordingEmailSender

    with session_factory() as session:
        user = _make_user(session, "consumer_void_rule")
        result = handle_domain_event(
            session,
            event_name="PicksSettled",
            detail=_detail(
                user.id, won=won, lost=lost, voided=voided, points=0, voided_nba_game_ids=void_ids
            ),
            email_sender=RecordingEmailSender(),
        )

        assert result is not None
        assert result.void_nba_game_id == expected
        assert (result.picks_won, result.picks_lost, result.picks_voided) == (won, lost, voided)


@pytest.mark.parametrize("preference", ["enabled", "no-row"])
def test_picks_settled_never_sends_email_while_a_follow_still_does(session_factory, preference):
    from app.notifications.consumer import handle_domain_event
    from app.notifications.email import RecordingEmailSender
    from app.notifications.models import NotificationPreference

    with session_factory() as session:
        user = _make_user(session, f"email_{preference.replace('-', '_')}")
        follower = _make_user(session, f"email_follower_{preference.replace('-', '_')}")
        if preference == "enabled":
            session.add(NotificationPreference(user_id=user.id, email_notifications_enabled=True))
            session.commit()
        sender = RecordingEmailSender()

        picks = handle_domain_event(
            session, event_name="PicksSettled", detail=_detail(user.id), email_sender=sender
        )
        assert picks is not None
        assert sender.sent == []

        follow = handle_domain_event(
            session,
            event_name="UserFollowed",
            detail={"follower_user_id": follower.id, "followed_user_id": user.id},
            email_sender=sender,
        )
        assert follow is not None
        assert len(sender.sent) == 1


def test_an_unknown_user_is_a_no_op_logged_at_info_without_ids(session_factory, monkeypatch):
    from app.notifications import consumer
    from app.notifications.email import RecordingEmailSender
    from app.notifications.models import Notification

    # alembic/env.py's fileConfig may have disabled this logger in an earlier test.
    monkeypatch.setattr(logging.getLogger(consumer.logger.name), "disabled", False)
    records: list[logging.LogRecord] = []

    class _Recording(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    handler = _Recording(level=logging.DEBUG)
    consumer.logger.addHandler(handler)
    previous_level = consumer.logger.level
    consumer.logger.setLevel(logging.DEBUG)
    try:
        with session_factory() as session:
            result = consumer.handle_domain_event(
                session,
                event_name="PicksSettled",
                detail=_detail(_MISSING_USER_ID),
                email_sender=RecordingEmailSender(),
            )
    finally:
        consumer.logger.removeHandler(handler)
        consumer.logger.setLevel(previous_level)

    assert result is None
    with session_factory() as session:
        assert session.scalars(select(Notification)).first() is None
    assert any(record.levelno == logging.INFO for record in records)
    standard_attributes = logging.makeLogRecord({}).__dict__
    for record in records:
        assert record.levelno <= logging.INFO
        extras = {k: v for k, v in record.__dict__.items() if k not in standard_attributes}
        assert str(_MISSING_USER_ID) not in f"{record.getMessage()} {extras}"


@pytest.mark.parametrize("state", ["inactive", "deleting"])
def test_a_deactivated_or_deleting_account_gets_no_row(lifecycle_case, state):
    from app.notifications.consumer import handle_domain_event
    from app.notifications.email import RecordingEmailSender
    from app.notifications.models import Notification

    user = lifecycle_case.seed(f"picks_{state}", state=state, with_media=False)
    sender = RecordingEmailSender()

    with lifecycle_case.factory() as session:
        result = handle_domain_event(
            session,
            event_name="PicksSettled",
            detail=_detail(user.user_id),
            email_sender=sender,
        )

    assert result is None
    assert sender.sent == []
    with lifecycle_case.factory() as session:
        assert session.query(Notification).count() == 0


@pytest.mark.parametrize("missing", ["user_id", "won", "lost", "voided", "points"])
def test_a_detail_missing_a_required_key_raises_key_error(session_factory, missing):
    from app.notifications.consumer import handle_domain_event
    from app.notifications.email import RecordingEmailSender
    from app.notifications.models import Notification

    with session_factory() as session:
        user = _make_user(session, f"malformed_{missing}")
        detail = _detail(user.id)
        del detail[missing]

        with pytest.raises(KeyError):
            handle_domain_event(
                session,
                event_name="PicksSettled",
                detail=detail,
                email_sender=RecordingEmailSender(),
            )

    with session_factory() as session:
        assert session.scalars(select(Notification)).first() is None


# --- The routes ----------------------------------------------------------------------


@pytest.fixture()
def api(session_factory):
    from app.notifications.routes import router

    application = FastAPI()
    application.include_router(router)

    def _session_override():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    application.dependency_overrides[get_session] = _session_override
    return application


def _as(application, user: User) -> None:
    from app.users.dependencies import get_current_user

    application.dependency_overrides[get_current_user] = lambda: user


def test_get_notifications_returns_the_picks_summary(api, session_factory):
    from app.notifications.models import Notification, NotificationType
    from app.posts.models import Post

    with session_factory() as session:
        me = _make_user(session, "routes_me")
        actor = _make_user(session, "routes_actor")
        # The list hides a repost notification whose repost no longer exists
        # (POSTS-007's undo), so the repost row needs a real repost behind it.
        original = Post(author_id=me.id, text="an original to repost")
        session.add(original)
        session.flush()
        repost = Post(author_id=actor.id, is_repost=True, original_post_id=original.id)
        session.add(repost)
        session.flush()
        base = datetime(2026, 11, 1, tzinfo=UTC)
        session.add_all(
            [
                _picks_row(me.id, picks_voided=1, created_at=base),
                _picks_row(
                    me.id,
                    picks_won=0,
                    picks_lost=0,
                    picks_voided=1,
                    picks_points=0,
                    void_nba_game_id=22_600_555,
                    created_at=base.replace(day=2),
                ),
                Notification(
                    recipient_user_id=me.id,
                    type=NotificationType.FOLLOW,
                    actor_user_id=actor.id,
                    reference_id=actor.id,
                    created_at=base.replace(day=3),
                ),
                Notification(
                    recipient_user_id=me.id,
                    type=NotificationType.REPLY,
                    actor_user_id=actor.id,
                    reference_id=41,
                    created_at=base.replace(day=4),
                ),
                Notification(
                    recipient_user_id=me.id,
                    type=NotificationType.REPOST,
                    actor_user_id=actor.id,
                    reference_id=repost.id,
                    created_at=base.replace(day=5),
                ),
            ]
        )
        session.commit()
        me_id = me.id
    _as(api, me)

    response = TestClient(api).get("/notifications")

    assert response.status_code == 200
    by_type: dict[str, list[dict]] = {}
    for item in response.json():
        by_type.setdefault(item["type"], []).append(item)
    lone_void, summary = by_type["picks_settled"]
    assert summary["reference_id"] is None
    assert summary["actor_user_id"] == me_id
    assert summary["picks"] == {
        "won": 6,
        "lost": 4,
        "voided": 1,
        "points": 68,
        "void_nba_game_id": None,
    }
    assert lone_void["picks"] == {
        "won": 0,
        "lost": 0,
        "voided": 1,
        "points": 0,
        "void_nba_game_id": 22_600_555,
    }
    for other in ("follow", "reply", "repost"):
        [item] = by_type[other]
        assert "picks" in item
        assert item["picks"] is None


def test_a_picks_settled_row_can_be_cleared(api, session_factory):
    from app.notifications.models import Notification

    with session_factory() as session:
        me = _make_user(session, "routes_clear")
        row = _picks_row(me.id)
        session.add(row)
        session.commit()
        row_id = row.id
    _as(api, me)
    client = TestClient(api)

    response = client.post(f"/notifications/{row_id}/clear")

    assert response.status_code == 204
    with session_factory() as session:
        assert session.get(Notification, row_id).cleared_at is not None
    assert client.get("/notifications").json() == []


def test_the_committed_contract_carries_the_picks_summary():
    schemas = json.loads(_OPENAPI_PATH.read_text(encoding="utf-8"))["components"]["schemas"]

    assert "picks" in schemas["NotificationOut"]["properties"]
    assert set(schemas["PicksSummaryOut"]["properties"]) == {
        "won",
        "lost",
        "voided",
        "points",
        "void_nba_game_id",
    }
    assert "picks_settled" in schemas["NotificationType"]["enum"]


# --- Account removal -----------------------------------------------------------------


def test_account_removal_deletes_only_the_removed_users_picks_rows(session_factory):
    from app.notifications.models import Notification
    from app.notifications.service import remove_account_notifications

    with session_factory() as session:
        removed = _make_user(session, "removal_removed")
        kept = _make_user(session, "removal_kept")
        session.add_all([_picks_row(removed.id), _picks_row(kept.id)])
        session.commit()
        removed_id, kept_id = removed.id, kept.id

        remove_account_notifications(session, removed_id, [])
        session.commit()

    with session_factory() as session:
        remaining = session.scalars(select(Notification)).all()
        assert [row.recipient_user_id for row in remaining] == [kept_id]


# --- Local dispatch, through the real composition root --------------------------------


def _clear_caches() -> None:
    get_settings.cache_clear()
    get_event_bus.cache_clear()
    app_dependencies._get_session_factory.cache_clear()


@pytest.fixture()
def local_stack(postgres_url, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.delenv("POST_EVENT_BUS_NAME", raising=False)
    monkeypatch.delenv("AWS_LAMBDA_FUNCTION_NAME", raising=False)
    monkeypatch.delenv("NOTIFICATION_FROM_ADDRESS", raising=False)
    _clear_caches()
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield make_session_factory(engine)
    # The app's own pool first: drop_all must not wait on its connections.
    app_dependencies._get_session_factory().kw["bind"].dispose()
    _clear_caches()
    clear_tables(engine)
    engine.dispose()


def test_local_dispatch_creates_the_row_in_process(local_stack):
    from app.notifications.models import Notification, NotificationType

    with local_stack() as session:
        user_id = _make_user(session, "local_dispatch").id

    get_event_bus().publish("PicksSettled", _detail(user_id))

    with local_stack() as session:
        [row] = session.scalars(select(Notification)).all()
        assert row.type == NotificationType.PICKS_SETTLED
        assert row.recipient_user_id == user_id
        assert row.picks_points == 68


# --- The Lambda path ------------------------------------------------------------------


@pytest.fixture()
def lambda_env(postgres_url, monkeypatch, session_factory):
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("COGNITO_REGION", "us-east-1")
    monkeypatch.delenv("NOTIFICATION_FROM_ADDRESS", raising=False)
    monkeypatch.delenv("AWS_ENDPOINT_URL", raising=False)
    get_settings.cache_clear()
    app_dependencies._get_session_factory.cache_clear()
    yield session_factory
    app_dependencies._get_session_factory().kw["bind"].dispose()
    get_settings.cache_clear()
    app_dependencies._get_session_factory.cache_clear()


def _sqs_event(message_id: str, detail: dict) -> dict:
    body = {
        "version": "0",
        "id": "11111111-1111-1111-1111-111111111111",
        "detail-type": "PicksSettled",
        "source": "fanwire",
        "account": "123456789012",
        "time": "2026-12-01T12:00:00Z",
        "region": "ca-central-1",
        "resources": [],
        "detail": detail,
    }
    return {"Records": [{"messageId": message_id, "body": json.dumps(body)}]}


def test_the_lambda_creates_the_row_and_reports_no_failures(lambda_env):
    from app.notifications.lambda_handler import handler
    from app.notifications.models import Notification, NotificationType

    with lambda_env() as session:
        user_id = _make_user(session, "lambda_user").id

    result = handler(_sqs_event("msg-picks", _detail(user_id)), None)

    assert result == {"batchItemFailures": []}
    with lambda_env() as session:
        [row] = session.scalars(select(Notification)).all()
        assert row.type == NotificationType.PICKS_SETTLED
        assert row.recipient_user_id == user_id


def test_the_lambda_reports_a_malformed_detail_as_a_batch_item_failure(lambda_env):
    from app.notifications.lambda_handler import handler
    from app.notifications.models import Notification

    with lambda_env() as session:
        detail = _detail(_make_user(session, "lambda_malformed").id)
    del detail["won"]

    result = handler(_sqs_event("msg-malformed", detail), None)

    assert result == {"batchItemFailures": [{"itemIdentifier": "msg-malformed"}]}
    with lambda_env() as session:
        assert session.scalars(select(Notification)).first() is None


# --- The module boundary --------------------------------------------------------------


def test_notifications_imports_nothing_from_predictions():
    # wiki/CodeContext/Modules/0x00-architecture.md "Connection rule": the
    # consumer owns its own PICKS_SETTLED = "PicksSettled" constant.
    sources = sorted((_BACKEND_DIR / "app" / "notifications").rglob("*.py"))
    assert sources
    offenders = []
    for path in sources:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = []
            if isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            elif isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            offenders += [
                f"{path.name}: {n}"
                for n in names
                if n == "app.predictions" or n.startswith("app.predictions.")
            ]
    assert offenders == []


def test_the_consumer_owns_its_picks_settled_constant():
    from app.notifications import consumer

    assert consumer.PICKS_SETTLED == "PicksSettled"


def test_the_check_text_never_names_the_enum_value(session_factory):
    # The upgrade adds the enum value in the same transaction, where using it is
    # unsafe (.ai/tasks/NOTIFICATIONS-003/brief.md "ADD VALUE inside Alembic's
    # transaction"); create_all's CHECK must agree with the migration's.
    with session_factory() as session:
        definition = session.execute(
            text(
                "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
                "WHERE conname = 'ck_notifications_picks_summary'"
            )
        ).scalar_one()
    assert "PICKS_SETTLED" not in definition.upper()
    assert "num_nulls" in definition

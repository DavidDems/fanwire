"""USERS-012: a stored users.email_verified flag, synced from the ID token.

Written before the implementation. The global leaderboards list only
accounts with a verified email (ADR 0040 item 2); ADR 0046 item 6 stores the
ID token's `email_verified` claim on the User row and writes it only when it
differs, so a board never asks Cognito per row. predictions/ also needs the
deactivated accounts (inactive_user_ids) to leave their picks out of the
community split.

The schema comes from Base.metadata.create_all, like every other users/
test; the Alembic revision is pinned by test_email_verified_migration.py.
Statement counts use the before_cursor_execute recorder from
tests/events/players_support.py.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.dialects import postgresql

from app.db import Base, make_engine, make_session_factory
from app.dependencies import get_event_bus, get_session
from app.eventbus import InMemoryEventPublisher, PostEventBus
from app.feed.routes import router as feed_router
from app.users.auth import FakeTokenVerifier, VerifiedIdentity
from app.users.dependencies import get_token_verifier
from app.users.models import User
from app.users.routes import router as users_router
from app.users.service import (
    create_user,
    inactive_user_ids,
    remove_account_user,
    soft_delete_user,
    sync_email_verified,
    verified_user_ids,
)
from tests.events.players_support import recorded_statements

RECENT_AUTH_TIME = int(datetime.now(UTC).timestamp())
STALE_AUTH_TIME = RECENT_AUTH_TIME - 3600
LONG_AGO = datetime(2020, 1, 1, tzinfo=UTC)
AUTH = {"Authorization": "Bearer any-token"}


@pytest.fixture()
def db(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield SimpleNamespace(engine=engine, factory=make_session_factory(engine))
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture()
def app(db):
    """The users and feed routers with only the session, the event bus and
    the token verifier overridden: get_current_identity, get_own_account,
    get_current_user and get_optional_current_user all run for real."""
    app = FastAPI()
    app.include_router(users_router)
    app.include_router(feed_router)

    def _session():
        session = db.factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_event_bus] = lambda: PostEventBus(InMemoryEventPublisher())
    return app


@pytest.fixture()
def client(app):
    return TestClient(app)


def _as_token(app, sub: str, *, email_verified: bool, auth_time: int = RECENT_AUTH_TIME) -> None:
    identity = VerifiedIdentity(sub=sub, auth_time=auth_time, email_verified=email_verified)
    app.dependency_overrides[get_token_verifier] = lambda: FakeTokenVerifier(identity)


def _user(db, sub: str, *, email_verified: bool = False) -> int:
    with db.factory() as session:
        user = create_user(
            session,
            cognito_sub=sub,
            username=sub.replace("-", "_"),
            date_of_birth=date(1990, 1, 1),
            email_verified=email_verified,
        )
        return user.id


def _stored(db, user_id: int) -> tuple[bool, datetime]:
    """The committed flag and updated_at, read on a fresh session."""
    with db.factory() as session:
        row = session.execute(
            select(User.email_verified, User.updated_at).where(User.id == user_id)
        ).one()
        return row.email_verified, row.updated_at


def _backdate(db, user_id: int) -> None:
    """Pin updated_at to a known past instant, so a sync that let the
    column's onupdate=func.now() fire would move it."""
    with db.factory() as session:
        session.execute(update(User).where(User.id == user_id).values(updated_at=LONG_AGO))
        session.commit()


def _users_updates(statements: list[str]) -> list[str]:
    return [s for s in statements if "UPDATE USERS" in " ".join(s.upper().split())]


# --- the column -------------------------------------------------------------


def test_user_email_verified_is_a_non_null_boolean_defaulting_to_false_on_the_server():
    column = User.__table__.c.email_verified

    assert column.type.python_type is bool
    assert column.nullable is False
    assert column.server_default is not None
    default = column.server_default.arg
    if not isinstance(default, str):
        default = str(default.compile(dialect=postgresql.dialect()))
    assert default.strip().lower() == "false"


def test_a_row_inserted_without_the_flag_reads_false(db):
    """Raw inserts elsewhere (seed_perf.py, other modules' tests) name no
    email_verified; the server default covers them."""
    with db.factory() as session:
        session.execute(
            User.__table__.insert().values(
                cognito_sub="sub-raw", username="raw_insert", date_of_birth=date(1990, 1, 1)
            )
        )
        session.commit()
        stored = session.scalar(select(User.email_verified).where(User.cognito_sub == "sub-raw"))

    assert stored is False


def test_create_user_defaults_email_verified_to_false(db):
    user_id = _user(db, "sub-create-default")

    assert _stored(db, user_id)[0] is False


def test_create_user_stores_the_given_email_verified(db):
    user_id = _user(db, "sub-create-verified", email_verified=True)

    assert _stored(db, user_id)[0] is True


# --- sync_email_verified ----------------------------------------------------


def test_sync_issues_no_statement_when_the_flag_already_equals_the_claim(db):
    user_id = _user(db, "sub-sync-equal", email_verified=True)
    with db.factory() as session:
        user = session.get(User, user_id)
        with recorded_statements(db.engine) as statements:
            sync_email_verified(session, user, True)

    assert statements == []


def test_sync_issues_one_conditional_update_when_the_claim_differs(db):
    user_id = _user(db, "sub-sync-one")
    with db.factory() as session:
        user = session.get(User, user_id)
        with recorded_statements(db.engine) as statements:
            sync_email_verified(session, user, True)

    assert len(statements) == 1, statements
    [statement] = statements
    normalised = " ".join(statement.upper().split())
    assert normalised.startswith("UPDATE USERS SET")
    assert "IS DISTINCT FROM" in normalised


def test_sync_commits_sets_the_attribute_and_keeps_updated_at(db):
    user_id = _user(db, "sub-sync-commit")
    _backdate(db, user_id)
    with db.factory() as session:
        user = session.get(User, user_id)
        sync_email_verified(session, user, True)

        assert user.email_verified is True

    # Read on another session: the sync committed its own transaction, and a
    # verification is not a profile edit.
    assert _stored(db, user_id) == (True, LONG_AGO)


def test_sync_follows_the_claim_back_to_false(db):
    user_id = _user(db, "sub-sync-back", email_verified=True)
    with db.factory() as session:
        user = session.get(User, user_id)
        sync_email_verified(session, user, False)

        assert user.email_verified is False

    assert _stored(db, user_id)[0] is False


# --- the request path -------------------------------------------------------


def test_get_me_syncs_the_flag_to_the_claim_both_ways_without_moving_updated_at(app, client, db):
    user_id = _user(db, "sub-route-me")
    _backdate(db, user_id)

    _as_token(app, "sub-route-me", email_verified=True)
    assert client.get("/users/me", headers=AUTH).status_code == 200
    assert _stored(db, user_id) == (True, LONG_AGO)

    _as_token(app, "sub-route-me", email_verified=False)
    assert client.get("/users/me", headers=AUTH).status_code == 200
    assert _stored(db, user_id) == (False, LONG_AGO)


def test_get_feed_with_a_token_syncs_through_get_optional_current_user(app, client, db):
    user_id = _user(db, "sub-route-feed")
    _backdate(db, user_id)

    _as_token(app, "sub-route-feed", email_verified=True)
    assert client.get("/feed", headers=AUTH).status_code == 200
    assert _stored(db, user_id) == (True, LONG_AGO)

    _as_token(app, "sub-route-feed", email_verified=False)
    assert client.get("/feed", headers=AUTH).status_code == 200
    assert _stored(db, user_id) == (False, LONG_AGO)


def test_an_unchanged_claim_writes_nothing_to_users(app, client, db):
    _user(db, "sub-route-same", email_verified=True)
    _as_token(app, "sub-route-same", email_verified=True)

    with recorded_statements(db.engine) as statements:
        response = client.get("/users/me", headers=AUTH)

    assert response.status_code == 200
    assert _users_updates(statements) == []


def test_delete_my_data_resolves_only_the_identity_and_never_writes_users(app, client, db):
    """Identity-only (narrow_retry): a stale sign-in is refused with 403
    before any deletion work, which is enough to show get_current_identity
    itself does not sync."""
    user_id = _user(db, "sub-route-delete")
    _as_token(app, "sub-route-delete", email_verified=True, auth_time=STALE_AUTH_TIME)

    with recorded_statements(db.engine) as statements:
        response = client.delete("/users/me/data", headers=AUTH)

    assert response.status_code == 403
    assert _users_updates(statements) == []
    assert _stored(db, user_id)[0] is False


def test_get_my_data_operation_never_writes_users(app, client, db):
    user_id = _user(db, "sub-route-operation")
    _as_token(app, "sub-route-operation", email_verified=True)

    with recorded_statements(db.engine) as statements:
        response = client.get("/users/me/data-operation", headers=AUTH)

    assert response.status_code == 404
    assert _users_updates(statements) == []
    assert _stored(db, user_id)[0] is False


def test_post_users_stores_the_claim_at_creation(app, client, db):
    _as_token(app, "sub-route-create", email_verified=True)

    response = client.post(
        "/users", json={"username": "route_create", "date_of_birth": "1990-01-01"}, headers=AUTH
    )

    assert response.status_code == 201
    assert _stored(db, response.json()["id"])[0] is True


def test_the_flag_is_not_part_of_the_api(app, client, db):
    """No API schema change: MeOut and PublicUserOut do not carry it."""
    user_id = _user(db, "sub-route-schema", email_verified=True)
    _as_token(app, "sub-route-schema", email_verified=True)

    assert "email_verified" not in client.get("/users/me", headers=AUTH).json()
    assert "email_verified" not in client.get(f"/users/{user_id}").json()


# --- verified_user_ids ------------------------------------------------------


def test_verified_user_ids_keeps_only_active_verified_rows(db):
    verified = _user(db, "sub-ids-verified", email_verified=True)
    unverified = _user(db, "sub-ids-unverified")
    deactivated = _user(db, "sub-ids-deactivated", email_verified=True)
    with db.factory() as session:
        soft_delete_user(session, deactivated)
    missing = max(verified, unverified, deactivated) + 1000

    with db.factory() as session:
        result = verified_user_ids(session, [verified, unverified, deactivated, missing])

    assert result == {verified}


def test_verified_user_ids_issues_no_statement_for_no_ids(db):
    with db.factory() as session, recorded_statements(db.engine) as statements:
        assert verified_user_ids(session, []) == set()

    assert statements == []


@pytest.mark.parametrize("count", [1, 25])
def test_verified_user_ids_issues_exactly_one_statement(db, count):
    ids = [_user(db, f"sub-ids-batch-{count}-{n}", email_verified=True) for n in range(count)]

    with db.factory() as session, recorded_statements(db.engine) as statements:
        assert verified_user_ids(session, ids) == set(ids)

    assert len(statements) == 1, statements


# --- inactive_user_ids ------------------------------------------------------


def test_inactive_user_ids_lists_only_deactivated_rows_in_one_statement(db):
    _user(db, "sub-inactive-active")
    deactivated = _user(db, "sub-inactive-deactivated")
    removed = _user(db, "sub-inactive-removed")
    with db.factory() as session:
        soft_delete_user(session, deactivated)
        soft_delete_user(session, removed)
        remove_account_user(session, removed)
        session.commit()
        assert session.scalar(select(User).where(User.id == removed)) is None

    with db.factory() as session, recorded_statements(db.engine) as statements:
        result = inactive_user_ids(session)

    assert result == {deactivated}
    assert len(statements) == 1, statements

"""PREDICTIONS-005 fixtures: the reads and the boards, against testcontainers
Postgres with the fixed database clock (tests/predictions/db_clock.py).

`reads_world` empties the tables, fixes the clock at READS_NOW and seeds two
teams and a featured model. `reads_api` is a TestClient on the real routes
with PREDICTIONS_ENABLED on; the app's session runs on the clock engine, and
`reads_api.state.caller` is the viewer: a seeded User, or None for a guest.
Both auth dependencies are overridden from it (get_optional_current_user for
the optional routes, get_own_account under get_current_user for /me/picks).

Every connection has lock_timeout 5 s and statement_timeout 30 s
(support.create_timed_schema).
"""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.db import make_session_factory
from app.dependencies import get_session, get_settings
from app.main import app
from app.settings import Settings
from app.users.auth import FakeTokenVerifier
from app.users.dependencies import get_optional_current_user, get_own_account, get_token_verifier
from tests.predictions import db_clock, support

#: The clock every reads test starts at, well before any seeded lock.
READS_NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


@pytest.fixture(scope="module")
def reads_db(postgres_url):
    db = support.create_timed_schema(postgres_url)
    yield db
    support.drop_schema(db)


@pytest.fixture()
def reads_world(reads_db):
    support.reset(reads_db.engine)
    db_clock.set_clock(reads_db.engine, READS_NOW)
    home, away = support.add_teams(reads_db.engine)
    return SimpleNamespace(
        engine=reads_db.engine,
        clock=reads_db.clock,
        home=home,
        away=away,
        model_id=support.add_model(reads_db.engine, "elo-v1", featured=True),
    )


@pytest.fixture()
def reads_api(reads_world):
    """A client on the real routes. `get(url)` sends a GET as the current
    `state.caller`; `count(url)` also returns how many statements the
    request ran on the app's engine (before_cursor_execute)."""
    saved = dict(app.dependency_overrides)
    factory = make_session_factory(reads_world.clock)
    settings = Settings(
        database_url="postgresql+psycopg://unused", _env_file=None, predictions_enabled=True
    )
    state = SimpleNamespace(caller=None)

    def _session():
        with factory() as session:
            yield session

    def _own_account():
        if state.caller is None:
            raise HTTPException(status_code=401, detail="Not authenticated")
        return state.caller

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_token_verifier] = lambda: FakeTokenVerifier(None)
    app.dependency_overrides[get_own_account] = _own_account
    app.dependency_overrides[get_optional_current_user] = lambda: state.caller
    client = TestClient(app)

    def get(url: str, *, as_=None, at=None):
        if at is not None:
            db_clock.set_clock(reads_world.engine, at)
        state.caller = as_
        return client.get(url)

    def count(url: str, *, as_=None):
        statements: list[str] = []

        def _record(conn, cursor, statement, parameters, context, executemany):
            statements.append(statement)

        event.listen(reads_world.clock, "before_cursor_execute", _record)
        try:
            response = get(url, as_=as_)
        finally:
            event.remove(reads_world.clock, "before_cursor_execute", _record)
        return response, len(statements)

    try:
        yield SimpleNamespace(client=client, state=state, get=get, count=count)
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(saved)

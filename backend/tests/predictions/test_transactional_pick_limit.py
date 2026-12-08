"""TRACK50-013: the recent-pick-row quota and write share one transaction.

The burst holds one real request immediately before its INSERT. Competitors
either finish (the old count-then-write race) or wait for its database
transaction; then the held request is released. There is no barrier after
acquiring serialization, and no sleep that makes the result depend on luck.
Removing transaction synchronization admits at least one extra pick.
"""

from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier, Event
from time import monotonic
from types import SimpleNamespace

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import event, text

from app import dependencies
from app.db import make_session_factory
from app.dependencies import get_event_bus, get_settings
from app.eventbus import InMemoryEventPublisher, PostEventBus
from app.main import app
from app.predictions.dependencies import get_pick_rate_limiter
from app.settings import Settings
from app.users.dependencies import get_own_account
from tests.predictions import db_clock, support

NOW = datetime(2027, 1, 15, 12, 0, tzinfo=UTC)
STARTS = datetime(2027, 1, 16, 19, 30)
FIRST_GAME = 22602000


@pytest.fixture(scope="module")
def db(postgres_url):
    database = support.create_timed_schema(postgres_url)
    yield database
    support.drop_schema(database)


@pytest.fixture()
def world(db, monkeypatch):
    support.reset(db.engine)
    home, away = support.add_teams(db.engine)
    picker = support.add_user(db.engine, "picker")
    other = support.add_user(db.engine, "other")
    settings = Settings(
        database_url="postgresql+psycopg://unused",
        _env_file=None,
        cognito_region="ca-central-1",
        cognito_user_pool_id="ca-central-1_fixturepool",
        cognito_app_client_id="fixture-client",
        predictions_enabled=True,
        account_lifecycle_enabled=False,
        account_lifecycle_cutover_at=None,
        pick_rate_limit_per_hour=5,
    )
    state = SimpleNamespace(
        engine=db.engine,
        clock=db.clock,
        home=home,
        away=away,
        picker=picker,
        other=other,
        settings=settings,
        publisher=InMemoryEventPublisher(),
        pause_game=None,
        paused=Event(),
        release=Event(),
        holder_pid=None,
    )
    saved = dict(app.dependency_overrides)
    factory = make_session_factory(db.clock)
    # Keep the production dependency's rollback/close path, not a test copy.
    monkeypatch.setattr(dependencies, "_get_session_factory", lambda: factory)
    monkeypatch.setattr(dependencies, "get_settings", lambda: settings)
    monkeypatch.setattr("app.users.lifecycle._settings", lambda: settings)
    app.dependency_overrides.pop(dependencies.get_session, None)
    app.dependency_overrides.pop(get_pick_rate_limiter, None)
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_event_bus] = lambda: PostEventBus(state.publisher)

    def caller(request: Request):
        return other if request.headers.get("x-fixture-user") == "other" else picker

    app.dependency_overrides[get_own_account] = caller

    def pause_insert(connection, cursor, statement, parameters, context, executemany):
        if (
            state.pause_game is not None
            and statement.lstrip().lower().startswith("insert into picks ")
            and parameters.get("nba_game_id") == state.pause_game
            and not state.paused.is_set()
        ):
            state.holder_pid = connection.connection.driver_connection.info.backend_pid
            state.paused.set()
            assert state.release.wait(timeout=15), "test did not release the held request"

    event.listen(db.clock, "before_cursor_execute", pause_insert)
    db_clock.set_clock(db.engine, NOW)
    try:
        yield state
    finally:
        state.release.set()
        event.remove(db.clock, "before_cursor_execute", pause_insert)
        app.dependency_overrides.clear()
        app.dependency_overrides.update(saved)


def _schedule(world, game: int) -> None:
    support.add_scheduled(
        world.engine,
        game,
        STARTS,
        home=world.home,
        away=world.away,
    )


def _put(world, game: int, *, user="picker", side="home", barrier=None):
    with TestClient(app) as client:
        if barrier is not None:
            barrier.wait(timeout=15)
        return client.put(
            f"/predictions/picks/{game}",
            json={"side": side},
            headers={"x-fixture-user": user},
        )


def _rows(world) -> list:
    with world.engine.connect() as connection:
        return connection.execute(
            text("SELECT user_id, nba_game_id, picked_side FROM picks ORDER BY id")
        ).all()


def _snapshot(world) -> tuple:
    with world.engine.connect() as connection:
        return tuple(
            tuple(connection.execute(text(f"SELECT * FROM {table} ORDER BY id")).all())
            for table in ("picks", "points_ledger", "model_predictions")
        )


def _wait_for_completion_or_transaction_wait(world, futures: list[Future]) -> None:
    """Observe progress without forcing a barrier inside a locked region.

    An unprotected implementation finishes the competitors while the first
    decision is held. A transactional implementation blocks them in Postgres.
    Both schedules can then be released and checked through responses/rows.
    """
    deadline = monotonic() + 4
    with world.engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        while monotonic() < deadline:
            if all(future.done() for future in futures):
                return
            blocked = connection.execute(
                text(
                    "SELECT EXISTS (SELECT 1 FROM pg_stat_activity "
                    "WHERE datname = current_database() "
                    "AND :holder = ANY(pg_blocking_pids(pid)))"
                ),
                {"holder": world.holder_pid},
            ).scalar_one()
            if blocked:
                return
    pytest.fail("competitors neither completed nor waited on the held database transaction")


@pytest.mark.parametrize("already_recent", [0, 4], ids=["empty-window", "one-slot-left"])
def test_twenty_same_user_requests_cannot_exceed_five_recent_rows(world, already_recent):
    """Removing quota/write serialization admits the held request as an extra."""
    for index in range(already_recent):
        support.add_pick(
            world.engine,
            user_id=world.picker.id,
            nba_game_id=FIRST_GAME - 100 - index,
            team_id=world.home,
            updated_at=NOW - timedelta(minutes=1),
        )
    games = list(range(FIRST_GAME, FIRST_GAME + 20))
    for game in games:
        _schedule(world, game)
    world.pause_game = games[0]
    barrier = Barrier(19)
    with ThreadPoolExecutor(max_workers=20) as executor:
        first = executor.submit(_put, world, games[0])
        try:
            assert world.paused.wait(timeout=5), "first eligible request did not reach its write"
            followers = [executor.submit(_put, world, game, barrier=barrier) for game in games[1:]]
            _wait_for_completion_or_transaction_wait(world, followers)
        finally:
            world.release.set()
        responses = [first.result(timeout=10), *(future.result(timeout=10) for future in followers)]

    statuses = [response.status_code for response in responses]
    assert statuses.count(200) == 5 - already_recent, statuses
    assert statuses.count(429) == 15 + already_recent, statuses
    accepted_games = {
        game for game, response in zip(games, responses) if response.status_code == 200
    }
    rows = _rows(world)
    assert len(rows) == 5
    assert {row.nba_game_id for row in rows if row.nba_game_id in games} == accepted_games
    assert {row.user_id for row in rows} == {world.picker.id}
    assert {row.picked_side for row in rows} == {"home"}
    assert world.publisher.published == []


def test_another_user_finishes_while_the_first_users_transaction_is_held(world):
    """A single global quota lock would block the independent user's write."""
    world.settings.pick_rate_limit_per_hour = 1
    for game in (FIRST_GAME, FIRST_GAME + 1, FIRST_GAME + 2):
        _schedule(world, game)
    world.pause_game = FIRST_GAME
    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(_put, world, FIRST_GAME)
        try:
            assert world.paused.wait(timeout=5)
            independent = executor.submit(_put, world, FIRST_GAME + 1, user="other")
            assert independent.result(timeout=3).status_code == 200
        finally:
            world.release.set()
        assert first.result(timeout=10).status_code == 200
    assert _put(world, FIRST_GAME + 2).status_code == 429
    assert {(row.user_id, row.nba_game_id) for row in _rows(world)} == {
        (world.picker.id, FIRST_GAME),
        (world.other.id, FIRST_GAME + 1),
    }
    assert world.publisher.published == []


def test_database_failure_rolls_back_and_releases_the_waiting_request(world):
    """A session-scoped leaked lock or persisted reservation would reject/hang the retry."""
    world.settings.pick_rate_limit_per_hour = 1
    for game in (FIRST_GAME, FIRST_GAME + 1):
        _schedule(world, game)
    model_id = support.add_model(world.engine)
    support.add_prediction(
        world.engine,
        model_id=model_id,
        nba_game_id=FIRST_GAME,
        home=world.home,
        away=world.away,
        tipoff_at=datetime(2027, 1, 17, 0, 30, tzinfo=UTC),
        home_win_prob="0.6000",
    )
    before = _snapshot(world)
    with world.engine.begin() as connection:
        connection.execute(
            text(
                "ALTER TABLE picks ADD CONSTRAINT track50_failed_write "
                "CHECK (nba_game_id <> 22602000)"
            )
        )
    world.pause_game = FIRST_GAME
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            failing = executor.submit(_put, world, FIRST_GAME)
            try:
                assert world.paused.wait(timeout=5)
                retry = executor.submit(_put, world, FIRST_GAME + 1)
                _wait_for_completion_or_transaction_wait(world, [retry])
            finally:
                world.release.set()
            assert failing.result(timeout=10).status_code == 503
            assert retry.result(timeout=10).status_code == 200
    finally:
        with world.engine.begin() as connection:
            connection.execute(text("ALTER TABLE picks DROP CONSTRAINT track50_failed_write"))
    after = _snapshot(world)
    assert after[1:] == before[1:]
    assert [(row.nba_game_id, row.picked_side) for row in _rows(world)] == [
        (FIRST_GAME + 1, "home")
    ]
    assert world.publisher.published == []

    rejected_before = _snapshot(world)
    assert _put(world, FIRST_GAME + 1, side="away").status_code == 429
    assert _snapshot(world) == rejected_before
    assert world.publisher.published == []


def test_edits_share_one_row_and_delete_then_repick_preserves_the_existing_quota(world):
    """Counting every edit or retaining deleted reservations changes the approved rule."""
    world.settings.pick_rate_limit_per_hour = 2
    for game in (FIRST_GAME, FIRST_GAME + 1):
        _schedule(world, game)
    first = _put(world, FIRST_GAME)
    assert first.status_code == 200
    for side in ("away", "home", "away", "home"):
        edited = _put(world, FIRST_GAME, side=side)
        assert edited.status_code == 200
        assert edited.json()["id"] == first.json()["id"]
    assert _put(world, FIRST_GAME + 1).status_code == 200
    before = _snapshot(world)
    assert _put(world, FIRST_GAME, side="away").status_code == 429
    assert _snapshot(world) == before
    with TestClient(app) as client:
        assert client.delete(f"/predictions/picks/{FIRST_GAME + 1}").status_code == 204
    assert _put(world, FIRST_GAME + 1, side="away").status_code == 200
    assert [(row.nba_game_id, row.picked_side) for row in _rows(world)] == [
        (FIRST_GAME, "home"),
        (FIRST_GAME + 1, "away"),
    ]
    assert world.publisher.published == []


def test_exact_database_hour_expiry_restores_capacity(world):
    """Using >= instead of > or a process clock rejects an exactly expired row."""
    world.settings.pick_rate_limit_per_hour = 1
    for game in (FIRST_GAME, FIRST_GAME + 1):
        _schedule(world, game)
    assert _put(world, FIRST_GAME).status_code == 200
    before = _snapshot(world)
    db_clock.set_clock(world.engine, NOW + timedelta(hours=1) - timedelta(microseconds=1))
    assert _put(world, FIRST_GAME + 1).status_code == 429
    assert _snapshot(world) == before
    db_clock.set_clock(world.engine, NOW + timedelta(hours=1))
    assert _put(world, FIRST_GAME + 1).status_code == 200
    assert len(_rows(world)) == 2
    assert world.publisher.published == []


def test_saturated_rejection_preserves_existing_picks_predictions_and_ledger(world):
    """Moving the quota check after a write would change stored state on 429."""
    world.settings.pick_rate_limit_per_hour = 1
    model_id = support.add_model(world.engine)
    for game in (FIRST_GAME, FIRST_GAME + 1):
        _schedule(world, game)
        support.add_prediction(
            world.engine,
            model_id=model_id,
            nba_game_id=game,
            home=world.home,
            away=world.away,
            tipoff_at=datetime(2027, 1, 17, 0, 30, tzinfo=UTC),
            home_win_prob="0.6000",
        )
    won_pick = support.add_pick(
        world.engine,
        user_id=world.picker.id,
        nba_game_id=FIRST_GAME - 1,
        team_id=world.home,
        updated_at=NOW - timedelta(hours=2),
        status="won",
    )
    support.add_ledger(world.engine, won_pick, 10)
    assert _put(world, FIRST_GAME).status_code == 200
    before = _snapshot(world)
    for game in (FIRST_GAME, FIRST_GAME + 1):
        response = _put(world, game, side="away")
        assert response.status_code == 429
        assert response.json() == {"detail": "pick rate limit exceeded"}
        assert _snapshot(world) == before
    assert world.publisher.published == []


def test_real_saturated_quota_preserves_game_validation_and_tipoff_precedence(world):
    """Checking quota before game validation or after tip-off changes the API contract."""
    world.settings.pick_rate_limit_per_hour = 1
    _schedule(world, FIRST_GAME)
    assert _put(world, FIRST_GAME).status_code == 200
    support.add_final(
        world.engine,
        FIRST_GAME + 1,
        STARTS,
        home=world.home,
        away=world.away,
    )
    support.add_scheduled(
        world.engine,
        FIRST_GAME + 2,
        STARTS,
        home=None,
        away=world.away,
    )
    support.add_scheduled(
        world.engine,
        FIRST_GAME + 3,
        datetime(2027, 1, 15, 6, 0),
        home=world.home,
        away=world.away,
    )
    before = _snapshot(world)
    cases = [
        (FIRST_GAME + 99, 404, "Game not found"),
        (FIRST_GAME + 1, 409, "pick_locked"),
        (FIRST_GAME + 2, 409, "teams_not_decided"),
        (FIRST_GAME + 3, 429, "pick rate limit exceeded"),
    ]
    for game, status, detail in cases:
        response = _put(world, game)
        assert response.status_code == status
        assert response.json() == {"detail": detail}
        assert _snapshot(world) == before
    assert world.publisher.published == []

"""PREDICTIONS-004: the settlement lock, and what run() leaves to its caller.

`settlement.locked(session)` holds a session-level
pg_try_advisory_lock(PREDICTIONS_LOCK_KEY) on a dedicated connection from
session.get_bind() for the whole block, so it spans the caller's commits,
and unlocks in a finally. Held elsewhere, it raises SettlementLocked (a
RuntimeError) at entry, before the block runs.

`settlement.run(session)` takes no lock, does not commit and publishes
nothing; the caller commits and then calls `settlement.publish`, whose
failures never undo the committed settlement. Against testcontainers Postgres
with the fixed clock (tests/predictions/db_clock.py).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import Engine, text

from app.db import make_session_factory
from app.dependencies import get_settings
from app.eventbus import EventPublisher, InMemoryEventPublisher, PostEventBus
from app.predictions import settlement
from app.predictions.settlement import PREDICTIONS_LOCK_KEY, SettlementLocked
from tests.predictions import db_clock, support

GAME = 22600401
STARTS = datetime(2027, 1, 15, 19, 30)  # US Eastern; the lock is 00:30Z next day
LOCK = datetime(2027, 1, 16, 0, 30, tzinfo=UTC)
CREATED = LOCK - timedelta(days=2)
AFTER = LOCK + timedelta(hours=3)


@pytest.fixture(scope="module")
def db(postgres_url):
    db = support.create_timed_schema(postgres_url)
    yield db
    support.drop_schema(db)


@pytest.fixture()
def world(db, monkeypatch):
    """One open home pick on a final the home side won, at AFTER."""
    monkeypatch.delenv("PREDICTION_VOID_AFTER_HOURS", raising=False)
    get_settings.cache_clear()
    support.reset(db.engine)
    home, away = support.add_teams(db.engine)
    picker = support.add_user(db.engine, "picker")
    support.add_scheduled(db.engine, GAME, STARTS, home=home, away=away)
    support.add_result(db.engine, GAME, STARTS, home=home, away=away, home_score=110, away_score=99)
    pick = support.add_pick(
        db.engine,
        user_id=picker.id,
        nba_game_id=GAME,
        team_id=home,
        updated_at=CREATED,
        game_date=date(2027, 1, 15),
    )
    db_clock.set_clock(db.engine, AFTER)
    yield SimpleNamespace(engine=db.engine, clock=db.clock, picker=picker, pick=pick)
    get_settings.cache_clear()


def _try_lock(engine: Engine) -> bool:
    """Whether another connection can take the key now; released if taken."""
    with engine.connect() as conn:
        taken = conn.execute(
            text("SELECT pg_try_advisory_lock(:k)"), {"k": PREDICTIONS_LOCK_KEY}
        ).scalar_one()
        if taken:
            conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": PREDICTIONS_LOCK_KEY})
        return taken


@contextmanager
def _held_elsewhere(engine: Engine) -> Iterator[None]:
    with engine.connect() as conn:
        conn.execute(text("SELECT pg_advisory_lock(:k)"), {"k": PREDICTIONS_LOCK_KEY})
        try:
            yield
        finally:
            conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": PREDICTIONS_LOCK_KEY})


def test_settlement_locked_is_a_runtime_error():
    assert issubclass(SettlementLocked, RuntimeError)


def test_entering_locked_while_held_elsewhere_raises_before_the_block(world):
    ran = []
    with (
        _held_elsewhere(world.engine),
        make_session_factory(world.clock)() as session,
        pytest.raises(SettlementLocked),
        settlement.locked(session),
    ):
        ran.append(True)
        settlement.run(session)
        session.commit()

    assert ran == []
    assert support.pick_state(world.engine, world.pick).status == "open"
    assert support.ledger_count(world.engine) == 0


def test_the_lock_is_held_for_the_whole_block_across_a_commit(world):
    assert _try_lock(world.engine)
    with make_session_factory(world.clock)() as session:
        with settlement.locked(session):
            assert not _try_lock(world.engine)
            settlement.run(session)
            session.commit()
            assert not _try_lock(world.engine)
        assert _try_lock(world.engine)
    assert support.pick_state(world.engine, world.pick).status == "won"


def test_the_lock_is_released_when_the_block_raises(world):
    with (
        make_session_factory(world.clock)() as session,
        pytest.raises(ZeroDivisionError),
        settlement.locked(session),
    ):
        _ = 1 / 0
    assert _try_lock(world.engine)


def test_two_locked_runs_never_double_award(world):
    factory = make_session_factory(world.clock)
    with factory() as first, factory() as second, settlement.locked(first):
        settlement.run(first)
        with pytest.raises(SettlementLocked), settlement.locked(second):
            settlement.run(second)
            second.commit()
        first.commit()

    assert support.pick_state(world.engine, world.pick).status == "won"
    assert [row[1] for row in support.ledger_of(world.engine, world.pick)] == [10]


def test_run_takes_no_lock_commits_nothing_and_publishes_nothing(world, monkeypatch):
    def _no_publish(self, event_name, detail):
        raise AssertionError(f"run() published {event_name}")

    monkeypatch.setattr(PostEventBus, "publish", _no_publish)
    with make_session_factory(world.clock)() as session:
        result = settlement.run(session)
        assert result.picks_won == 1
        assert _try_lock(world.engine)
        # Another connection does not see the run's writes until the caller commits.
        assert support.pick_state(world.engine, world.pick).status == "open"
        assert support.ledger_count(world.engine) == 0
        session.rollback()

    assert support.pick_state(world.engine, world.pick).status == "open"
    assert support.ledger_count(world.engine) == 0


class _Raising(EventPublisher):
    def put_event(self, *, source: str, detail_type: str, detail: str) -> None:
        raise RuntimeError("bus is down")


def test_a_failed_publish_leaves_the_committed_settlement(world):
    with make_session_factory(world.clock)() as session, settlement.locked(session):
        result = settlement.run(session)
        session.commit()

    assert settlement.publish(result, PostEventBus(_Raising())) == 0
    assert support.pick_state(world.engine, world.pick).status == "won"
    assert [row[1] for row in support.ledger_of(world.engine, world.pick)] == [10]


def test_publish_after_the_commit_sends_one_event_per_changed_user(world):
    with make_session_factory(world.clock)() as session, settlement.locked(session):
        result = settlement.run(session)
        session.commit()

    publisher = InMemoryEventPublisher()
    assert settlement.publish(result, PostEventBus(publisher)) == 1
    [event] = publisher.published
    assert event.name == settlement.PICKS_SETTLED
    assert event.detail["user_id"] == world.picker.id
    assert event.detail["won"] == 1
    assert event.detail["points"] == 10

"""PREDICTIONS-009: the forecast step in PredictionsBatch.

A run settles (PREDICTIONS-004), commits and publishes PicksSettled first;
then app.predictions.live.refresh_forecasts runs in its own transaction,
still under PREDICTIONS_LOCK_KEY (the batch's one session-level lock). A
forecast failure leaves settlement committed and published and reports every
record in batchItemFailures. PREDICTIONS_ENABLED gates routes only, never the
batch. Each live model's report is logged as one line starting with its key.

The batch passes the current time as `now`, so these tests are anchored on
the real clock: the fixed database clock is set to the same instant, and
every past tip-off sits hours clear of it. refresh_forecasts is replaced on
app.predictions.live and, if the batch imported the name, on the batch
module too.
"""

from __future__ import annotations

import importlib
import json
import logging
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import text

from app import dependencies
from app.db import make_session_factory
from app.eventbus import InMemoryEventPublisher, PostEventBus
from app.predictions import live, settlement
from tests.predictions import db_clock, support
from tests.predictions.live_support import (
    ELO_KEY,
    add_elo,
    add_stored_prediction,
    count,
    eastern,
    instant,
    prediction_rows,
    predictions_by_game,
)

GAME = 22600301  # final in this run
COMING = 22600302
SEASON = "2026-27"
CANARY = "batch-forecast-canary-password"
FORECAST_COLUMNS = (
    "model_id",
    "nba_game_id",
    "season",
    "home_team_id",
    "away_team_id",
    "tipoff_at",
    "home_win_prob",
    "expected_margin",
    "expected_total",
    "inputs",
    "computed_at",
)


def _batch():
    return importlib.import_module("app.predictions.batch_handler")


def _record(number, kind="SportsDataLoaded"):
    return {
        "messageId": f"m{number}",
        "body": json.dumps({"detail-type": kind, "source": "fanwire", "detail": {}}),
    }


def _failures(*numbers):
    return {"batchItemFailures": [{"itemIdentifier": f"m{number}"} for number in numbers]}


@pytest.fixture(autouse=True)
def enable_batch_loggers(monkeypatch):
    # Alembic env.py's fileConfig disables existing loggers if a migration runs earlier.
    for name in ("app.predictions.settlement", "app.predictions.batch_handler"):
        monkeypatch.setattr(logging.getLogger(name), "disabled", False)
    monkeypatch.setattr(logging.getLogger("app.predictions.live"), "disabled", False)


@pytest.fixture(scope="module")
def db(postgres_url):
    database = support.create_timed_schema(postgres_url)
    yield database
    support.drop_schema(database)


@pytest.fixture
def world(db, monkeypatch):
    """The clock at the real now. Two earlier finals; GAME tipped off 3 hours
    ago, is final (home won) and has an open elo-mov-1 prediction and an
    open home pick; COMING tips off in 2 days."""
    now = datetime.now(UTC).replace(microsecond=0)
    support.reset(db.engine)
    db_clock.set_clock(db.engine, now)
    factory = make_session_factory(db.clock)
    monkeypatch.setattr(dependencies, "_get_session_factory", lambda: factory)
    monkeypatch.setenv("DATABASE_URL", f"postgresql+psycopg://fixture:{CANARY}@localhost/fixture")
    monkeypatch.setenv("PREDICTION_VOID_AFTER_HOURS", "96")
    dependencies.get_settings.cache_clear()
    engine = db.engine
    home, away = support.add_teams(engine)
    model_id = add_elo(engine)
    for game, days_ago, home_score, away_score in (
        (22600101, 20, 104, 99),
        (22600102, 10, 95, 101),
    ):
        support.add_result(
            engine,
            game,
            eastern(now - timedelta(days=days_ago)),
            home=home,
            away=away,
            home_score=home_score,
            away_score=away_score,
            season=SEASON,
        )
    starts = eastern(now - timedelta(hours=3))
    support.add_scheduled(engine, GAME, starts, home=home, away=away, season=SEASON)
    support.add_result(
        engine, GAME, starts, home=home, away=away, home_score=110, away_score=101, season=SEASON
    )
    prediction = add_stored_prediction(
        engine,
        model_id=model_id,
        nba_game_id=GAME,
        home=home,
        away=away,
        tipoff_at=instant(starts),
    )
    picker = support.add_user(engine, "picker")
    pick = support.add_pick(
        engine,
        user_id=picker.id,
        nba_game_id=GAME,
        team_id=home,
        season=SEASON,
        game_date=starts.date(),
        updated_at=instant(starts) - timedelta(days=1),
    )
    support.add_scheduled(
        engine, COMING, eastern(now + timedelta(days=2)), home=away, away=home, season=SEASON
    )
    publisher = InMemoryEventPublisher()
    yield SimpleNamespace(
        engine=engine,
        now=now,
        home=home,
        away=away,
        model_id=model_id,
        prediction=prediction,
        pick=pick,
        publisher=publisher,
        bus=PostEventBus(publisher),
    )
    dependencies.get_settings.cache_clear()


def _wire(batch, world, monkeypatch):
    monkeypatch.setattr(batch, "_event_bus", lambda: world.bus)


def _replace_refresh(batch, monkeypatch, replacement):
    monkeypatch.setattr(live, "refresh_forecasts", replacement)
    monkeypatch.setattr(batch, "refresh_forecasts", replacement, raising=False)


def _forecast_columns(row) -> tuple:
    return tuple(getattr(row, name) for name in FORECAST_COLUMNS)


def _lock_is_held(engine) -> bool:
    key = settlement.PREDICTIONS_LOCK_KEY
    with engine.connect() as conn:
        acquired = conn.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": key}).scalar_one()
        if acquired:
            conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": key})
    return not acquired


def test_settlement_commits_and_publishes_before_the_forecast_step(world, monkeypatch):
    batch = _batch()
    _wire(batch, world, monkeypatch)
    before = prediction_rows(world.engine)[world.prediction]
    real_settle, real_refresh = settlement.run, live.refresh_forecasts
    calls = []
    seen_at_forecast = []

    def settle(session, **kwargs):
        calls.append("settle")
        return real_settle(session, **kwargs)

    def refresh(session, *, now):
        calls.append("forecast")
        seen_at_forecast.append(
            (
                support.prediction_state(world.engine, world.prediction),
                support.pick_state(world.engine, world.pick).status,
                len(world.publisher.published),
                _lock_is_held(world.engine),
            )
        )
        return real_refresh(session, now=now)

    monkeypatch.setattr(settlement, "run", settle)
    _replace_refresh(batch, monkeypatch, refresh)

    assert batch.handler({"Records": [_record(1)]}, None) == _failures()

    assert calls == ["settle", "forecast"]
    # Committed (seen from another connection), published, lock still held.
    assert seen_at_forecast == [(("final", True), "won", 1, True)]
    after = prediction_rows(world.engine)[world.prediction]
    assert (after.status, after.home_won) == ("final", True)
    assert _forecast_columns(after) == _forecast_columns(before)
    rows = predictions_by_game(world.engine, world.model_id)
    assert set(rows) == {GAME, COMING}
    assert rows[COMING].status == "open"
    assert not _lock_is_held(world.engine)


def test_a_forecast_failure_keeps_settlement_and_fails_every_record(world, monkeypatch):
    batch = _batch()
    _wire(batch, world, monkeypatch)
    real_refresh = live.refresh_forecasts

    def fail(session, *, now):
        real_refresh(session, now=now)
        raise RuntimeError("forecast failed")

    _replace_refresh(batch, monkeypatch, fail)

    result = batch.handler({"Records": [_record(1), _record(2, "PredictionsDailyRun")]}, None)

    assert result == _failures(1, 2)
    assert support.prediction_state(world.engine, world.prediction) == ("final", True)
    assert support.pick_state(world.engine, world.pick).status == "won"
    assert support.ledger_count(world.engine) == 1
    assert [event.name for event in world.publisher.published] == [settlement.PICKS_SETTLED]
    # The forecast step's own transaction rolled back.
    assert count(world.engine, "team_ratings") == 0
    assert COMING not in predictions_by_game(world.engine, world.model_id)


def test_the_batch_writes_forecasts_with_the_http_flag_off(world, monkeypatch):
    batch = _batch()
    _wire(batch, world, monkeypatch)
    monkeypatch.setenv("PREDICTIONS_ENABLED", "false")

    assert dependencies.get_settings().predictions_enabled is False
    assert batch.handler({"Records": [_record(1, "PredictionsDailyRun")]}, None) == _failures()

    row = predictions_by_game(world.engine, world.model_id)[COMING]
    assert row.status == "open"
    assert row.home_team_id == world.away
    assert count(world.engine, "team_ratings") == 2 * 3


def test_the_batch_logs_one_line_per_live_model(world, monkeypatch, caplog):
    batch = _batch()
    _wire(batch, world, monkeypatch)
    caplog.set_level(logging.INFO)

    assert batch.handler({"Records": [_record(1)]}, None) == _failures()

    lines = [message for message in caplog.messages if message.startswith(f"{ELO_KEY}:")]
    assert len(lines) == 1


def test_a_second_delivery_settles_nothing_and_writes_no_forecast(world, monkeypatch):
    batch = _batch()
    _wire(batch, world, monkeypatch)
    assert batch.handler({"Records": [_record(1)]}, None) == _failures()
    predictions = prediction_rows(world.engine)
    world.publisher.published.clear()

    assert batch.handler({"Records": [_record(2)]}, None) == _failures()

    assert prediction_rows(world.engine) == predictions
    assert world.publisher.published == []

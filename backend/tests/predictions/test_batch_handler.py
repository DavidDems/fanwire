"""PredictionsBatch against the same Postgres schema and clock as settlement."""

import importlib
import json
import logging
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sqlalchemy import text

from app import dependencies
from app.db import make_session_factory
from app.eventbus import InMemoryEventPublisher, PostEventBus
from app.predictions import settlement
from tests.predictions import db_clock, support

GAME = 22600301
START = datetime(2027, 1, 15, 19, 30)
TIPOFF = datetime(2027, 1, 16, 0, 30, tzinfo=UTC)
SEASON = "2026-27"
DAILY = "PredictionsDailyRun"
LOADED = "SportsDataLoaded"
CANARY = "batch-leak-canary-password"


def _batch():
    return importlib.import_module("app.predictions.batch_handler")


def _record(number, kind=LOADED):
    return {
        "messageId": f"m{number}",
        "body": json.dumps({"detail-type": kind, "source": "fanwire", "detail": {}}),
    }


def _invoke(batch, *records):
    return batch.handler({"Records": records or [_record(1)]}, None)


def _failures(*numbers):
    return {"batchItemFailures": [{"itemIdentifier": f"m{number}"} for number in numbers]}


@pytest.fixture(autouse=True)
def enable_batch_loggers(monkeypatch):
    # Alembic env.py's fileConfig disables existing loggers if a migration runs earlier.
    monkeypatch.setattr(settlement.logger, "disabled", False)
    monkeypatch.setattr(logging.getLogger("app.predictions.batch_handler"), "disabled", False)


@pytest.fixture(scope="module")
def db(postgres_url):
    database = support.create_timed_schema(postgres_url)
    yield database
    support.drop_schema(database)


@pytest.fixture
def world(db, monkeypatch):
    support.reset(db.engine)
    db_clock.set_clock(db.engine, TIPOFF + timedelta(hours=3))
    factory = make_session_factory(db.clock)
    monkeypatch.setattr(dependencies, "_get_session_factory", lambda: factory)
    monkeypatch.setenv("DATABASE_URL", f"postgresql+psycopg://fixture:{CANARY}@localhost/fixture")
    monkeypatch.setenv("PREDICTION_VOID_AFTER_HOURS", "96")
    dependencies.get_settings.cache_clear()
    home, away = support.add_teams(db.engine)
    publisher = InMemoryEventPublisher()
    yield SimpleNamespace(
        engine=db.engine,
        home=home,
        away=away,
        picker=support.add_user(db.engine, "picker"),
        other=support.add_user(db.engine, "other"),
        publisher=publisher,
        bus=PostEventBus(publisher),
    )
    dependencies.get_settings.cache_clear()


def _wire(batch, world, monkeypatch):
    monkeypatch.setattr(batch, "_event_bus", lambda: world.bus)


def _pick(world, game=GAME, *, user=None, side="home", season=SEASON):
    return support.add_pick(
        world.engine,
        user_id=(user or world.picker).id,
        nba_game_id=game,
        team_id=world.home if side == "home" else world.away,
        side=side,
        season=season,
        game_date=date(2027, 1, 15),
        updated_at=TIPOFF - timedelta(days=2),
    )


def _final(world, game=GAME):
    support.add_scheduled(world.engine, game, START, home=world.home, away=world.away)
    support.add_result(
        world.engine,
        game,
        START,
        home=world.home,
        away=world.away,
        home_score=110,
        away_score=101,
    )


def _snapshot(world):
    with world.engine.connect() as conn:
        return tuple(
            conn.execute(text(f"SELECT * FROM {table} ORDER BY id")).all()
            for table in ("picks", "model_predictions", "points_ledger")
        )


def _try_lock(conn):
    return conn.execute(
        text("SELECT pg_try_advisory_lock(:key)"), {"key": settlement.PREDICTIONS_LOCK_KEY}
    ).scalar_one()


def _unlock(conn):
    conn.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": settlement.PREDICTIONS_LOCK_KEY})


def _metric(capsys, count):
    documents = [
        json.loads(line) for line in capsys.readouterr().out.splitlines() if line.startswith("{")
    ]
    metrics = [doc for doc in documents if "PicksSettledPublishFailed" in doc]
    assert len(metrics) == 1
    assert metrics[0]["PicksSettledPublishFailed"] == count
    assert {
        "Namespace": "Fanwire/Predictions",
        "Dimensions": [[]],
        "Metrics": [{"Name": "PicksSettledPublishFailed", "Unit": "Count"}],
    } in metrics[0]["_aws"]["CloudWatchMetrics"]


def test_ten_trigger_records_run_once(world, monkeypatch, caplog, capsys):
    batch = _batch()
    _wire(batch, world, monkeypatch)
    run = Mock(wraps=settlement.run)
    hook = Mock(wraps=batch.run_model_step)
    monkeypatch.setattr(settlement, "run", run)
    monkeypatch.setattr(batch, "run_model_step", hook)
    caplog.set_level(logging.INFO)
    records = [_record(i, DAILY if i % 2 else LOADED) for i in range(10)]

    assert batch.ACCEPTED_DETAIL_TYPES == frozenset({DAILY, LOADED})
    assert batch.DAILY_RUN == DAILY
    assert _invoke(batch, *records) == _failures()
    run.assert_called_once()
    hook.assert_called_once_with(run.call_args.args[0])
    assert caplog.messages.count("settled 0 picks, 0 voided") == 1
    _metric(capsys, 0)


@pytest.mark.parametrize("include_valid", [True, False])
def test_invalid_records_fail_individually(world, monkeypatch, include_valid):
    batch = _batch()
    _wire(batch, world, monkeypatch)
    run = Mock(wraps=settlement.run)
    hook = Mock()
    monkeypatch.setattr(settlement, "run", run)
    monkeypatch.setattr(batch, "run_model_step", hook)
    records = [
        {"messageId": "m1", "body": "invalid JSON"},
        {"messageId": "m2", "body": "{}"},
        _record(3, "PostCreated"),
        {"messageId": "m4", "body": "[]"},
        _record(5, []),
    ]
    if include_valid:
        records.insert(1, {"messageId": "valid", "body": '{"detail-type": "SportsDataLoaded"}'})

    assert _invoke(batch, *records) == _failures(1, 2, 3, 4, 5)
    assert run.call_count == hook.call_count == int(include_valid)


def test_lock_spans_settlement_and_hook(world, monkeypatch):
    batch = _batch()
    _wire(batch, world, monkeypatch)
    run = settlement.run
    observations = []

    with world.engine.connect() as observer:

        def probe(stage):
            acquired = _try_lock(observer)
            observations.append((stage, acquired))
            if acquired:
                _unlock(observer)

        def settle(session):
            probe("settlement")
            return run(session)

        monkeypatch.setattr(settlement, "run", settle)
        monkeypatch.setattr(batch, "run_model_step", lambda session: probe("hook"))

        assert _invoke(batch) == _failures()
        probe("after")

    assert observations == [("settlement", False), ("hook", False), ("after", True)]


def test_busy_lock_returns_valid_records_for_redelivery(world, monkeypatch, caplog):
    batch = _batch()
    _wire(batch, world, monkeypatch)
    _final(world)
    _pick(world)
    before = _snapshot(world)
    run = Mock()
    hook = Mock()
    monkeypatch.setattr(settlement, "run", run)
    monkeypatch.setattr(batch, "run_model_step", hook)

    with world.engine.connect() as holder:
        assert _try_lock(holder)
        try:
            assert _invoke(batch, _record(1), _record(2, DAILY)) == _failures(1, 2)
        finally:
            _unlock(holder)

    run.assert_not_called()
    hook.assert_not_called()
    assert _snapshot(world) == before
    assert world.publisher.published == []
    assert ("WARNING", "a predictions run is already running") in [
        (entry.levelname, entry.getMessage()) for entry in caplog.records
    ]


def test_committed_event_has_counts_signed_points_latest_season_and_sorted_voids(
    world, monkeypatch, caplog
):
    batch = _batch()
    _wire(batch, world, monkeypatch)
    caplog.set_level(logging.INFO)
    _final(world)
    _final(world, GAME + 1)
    won = _pick(world)
    lost = _pick(world, GAME + 1, side="away")
    support.set_status(world.engine, lost, "won")
    support.add_ledger(world.engine, lost, 14)
    _pick(world, GAME + 3, season="2027-28")
    _pick(world, GAME + 2)
    unchanged = _pick(world, GAME, user=world.other)
    support.set_status(world.engine, unchanged, "won")
    support.add_ledger(world.engine, unchanged, 10)
    put_event = world.publisher.put_event
    visible_at_publish = []

    def observe_publish(**kwargs):
        visible_at_publish.append(
            (support.pick_state(world.engine, won).status, support.ledger_count(world.engine))
        )
        put_event(**kwargs)

    monkeypatch.setattr(world.publisher, "put_event", observe_publish)

    assert _invoke(batch) == _failures()
    assert visible_at_publish == [("won", 4)]
    (event,) = world.publisher.published
    assert event.name == "PicksSettled"
    detail = event.detail.copy()
    assert datetime.fromisoformat(detail.pop("published_at")).tzinfo is not None
    assert detail == {
        "user_id": world.picker.id,
        "season": "2027-28",
        "game_day": "2027-01-15",
        "won": 1,
        "lost": 1,
        "voided": 2,
        "points": -4,
        "voided_nba_game_ids": [GAME + 2, GAME + 3],
    }
    assert caplog.messages.count("settled 2 picks, 2 voided") == 1


def test_settlement_error_rolls_back_closes_session_and_redacts(world, monkeypatch, caplog, capsys):
    batch = _batch()
    _wire(batch, world, monkeypatch)
    _final(world)
    _pick(world)
    before = _snapshot(world)
    session = dependencies.open_session()
    rollback = Mock(wraps=session.rollback)
    close = Mock(wraps=session.close)
    monkeypatch.setattr(session, "rollback", rollback)
    monkeypatch.setattr(session, "close", close)
    monkeypatch.setattr(dependencies, "_get_session_factory", lambda: lambda: session)
    run = settlement.run
    hook = Mock()
    monkeypatch.setattr(batch, "run_model_step", hook)
    database_url = dependencies.get_settings().database_url

    def fail(active_session):
        run(active_session)
        raise RuntimeError(f"settlement canary reason: {database_url} ({CANARY})")

    monkeypatch.setattr(settlement, "run", fail)

    assert _invoke(batch, _record(1), _record(2, DAILY)) == _failures(1, 2)
    rollback.assert_called_once()
    close.assert_called_once()
    assert _snapshot(world) == before
    assert world.publisher.published == []
    hook.assert_not_called()
    captured = capsys.readouterr()
    assert "RuntimeError" in caplog.text
    assert "settlement canary reason" in caplog.text
    assert CANARY not in caplog.text + captured.out + captured.err
    assert database_url not in caplog.text + captured.out + captured.err


def test_duplicate_delivery_writes_and_publishes_nothing(world, monkeypatch):
    batch = _batch()
    _wire(batch, world, monkeypatch)
    _final(world)
    _pick(world)
    model_id = support.add_model(world.engine)
    # Not live: since PREDICTIONS-009 the batch runs every live model, and
    # "elo-v1" is not in the registry (a live one would raise LookupError).
    with world.engine.begin() as conn:
        conn.execute(
            text("UPDATE prediction_models SET status = 'retired' WHERE id = :id"),
            {"id": model_id},
        )
    support.add_prediction(
        world.engine,
        model_id=model_id,
        nba_game_id=GAME,
        home=world.home,
        away=world.away,
        tipoff_at=TIPOFF,
        home_win_prob="0.6000",
    )
    record = _record(1)
    assert _invoke(batch, record) == _failures()
    before = _snapshot(world)
    assert tuple(map(len, before)) == (1, 1, 1)
    assert len(world.publisher.published) == 1
    world.publisher.published.clear()

    assert _invoke(batch, record) == _failures()
    assert _snapshot(world) == before
    assert world.publisher.published == []


def test_publish_failure_is_counted_and_other_users_still_publish(
    world, monkeypatch, caplog, capsys
):
    batch = _batch()
    _wire(batch, world, monkeypatch)
    _final(world)
    pick = _pick(world)
    _pick(world, user=world.other)
    put_event = world.publisher.put_event

    def fail_first(**kwargs):
        if json.loads(kwargs["detail"])["user_id"] == world.picker.id:
            raise RuntimeError(CANARY)
        put_event(**kwargs)

    monkeypatch.setattr(world.publisher, "put_event", fail_first)

    assert _invoke(batch) == _failures()
    assert support.pick_state(world.engine, pick).status == "won"
    (event,) = world.publisher.published
    assert event.detail.copy()["user_id"] == world.other.id
    assert any(
        entry.levelno == logging.ERROR
        and "PicksSettled was not published" in entry.getMessage()
        and "RuntimeError" in entry.getMessage()
        for entry in caplog.records
    )
    assert CANARY not in caplog.text
    _metric(capsys, 1)


def test_event_bus_construction_failure_counts_all_unsent_users_without_retry(
    world, monkeypatch, caplog, capsys
):
    """Unavailable publication must preserve settlement and count every recipient."""
    batch = _batch()
    _final(world)
    first_pick = _pick(world)
    second_pick = _pick(world, user=world.other)
    committed_at_bus_construction = []

    def unavailable_bus():
        committed_at_bus_construction.append(
            (
                support.pick_state(world.engine, first_pick).status,
                support.pick_state(world.engine, second_pick).status,
                support.ledger_count(world.engine),
            )
        )
        raise RuntimeError(CANARY)

    monkeypatch.setattr(batch, "_event_bus", unavailable_bus)

    assert _invoke(batch, _record(1), _record(2, DAILY)) == _failures()
    assert committed_at_bus_construction == [("won", "won", 2)]
    assert support.pick_state(world.engine, first_pick).status == "won"
    assert support.pick_state(world.engine, second_pick).status == "won"
    assert support.ledger_count(world.engine) == 2
    assert world.publisher.published == []
    assert any(
        entry.levelno == logging.ERROR
        and "PicksSettled was not published" in entry.getMessage()
        and "RuntimeError" in entry.getMessage()
        for entry in caplog.records
    )
    assert CANARY not in caplog.text
    _metric(capsys, 2)


def test_hook_failure_preserves_committed_rows_and_published_events(world, monkeypatch):
    batch = _batch()
    _wire(batch, world, monkeypatch)
    _final(world)
    pick = _pick(world)
    observed = []

    def fail(session):
        observed.append(
            (support.pick_state(world.engine, pick).status, len(world.publisher.published))
        )
        raise RuntimeError("model failed")

    monkeypatch.setattr(batch, "run_model_step", fail)

    assert _invoke(batch, _record(1), _record(2, DAILY)) == _failures(1, 2)
    assert observed == [("won", 1)]
    assert support.pick_state(world.engine, pick).status == "won"
    assert support.ledger_count(world.engine) == 1
    assert len(world.publisher.published) == 1


def test_hook_failure_then_successful_redelivery_preserves_rows_and_does_not_republish(
    world, monkeypatch
):
    """Recovery reruns the hook without awarding or announcing settled picks twice."""
    batch = _batch()
    _wire(batch, world, monkeypatch)
    _final(world)
    pick = _pick(world)
    hook_observations = []

    def fail_once(session):
        hook_observations.append(
            (
                support.pick_state(world.engine, pick).status,
                support.ledger_count(world.engine),
                len(world.publisher.published),
            )
        )
        if len(hook_observations) == 1:
            raise RuntimeError("transient model hook failure")

    monkeypatch.setattr(batch, "run_model_step", fail_once)
    record = _record(1)

    assert _invoke(batch, record) == _failures(1)
    before_redelivery = _snapshot(world)
    assert tuple(map(len, before_redelivery)) == (1, 0, 1)
    assert support.pick_state(world.engine, pick).status == "won"
    events_before_redelivery = list(world.publisher.published)
    assert len(events_before_redelivery) == 1
    assert events_before_redelivery[0].name == "PicksSettled"
    assert events_before_redelivery[0].detail["user_id"] == world.picker.id

    assert _invoke(batch, record) == _failures()
    assert hook_observations == [("won", 1, 1), ("won", 1, 1)]
    assert _snapshot(world) == before_redelivery
    assert world.publisher.published == events_before_redelivery


def test_batch_settles_with_http_flag_off(world, monkeypatch):
    batch = _batch()
    _wire(batch, world, monkeypatch)
    monkeypatch.setenv("PREDICTIONS_ENABLED", "false")
    _final(world)
    pick = _pick(world)

    assert dependencies.get_settings().predictions_enabled is False
    assert _invoke(batch, _record(1, DAILY)) == _failures()
    assert support.pick_state(world.engine, pick).status == "won"


def test_completed_run_logs_info_with_lambda_root_at_warning(world, monkeypatch, caplog):
    batch = _batch()
    _wire(batch, world, monkeypatch)
    root = logging.getLogger()
    previous_level = root.level
    root.setLevel(logging.WARNING)
    try:
        assert _invoke(batch) == _failures()
        assert (batch.__name__, logging.INFO, "settled 0 picks, 0 voided") in caplog.record_tuples
    finally:
        root.setLevel(previous_level)

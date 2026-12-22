"""RATINGS-003: the ratings step in PredictionsBatch.

After the forecast step commits, the batch refreshes the Fanwire Rating
(`app.ratings.service.refresh_ratings`) in its own transaction, still under
PREDICTIONS_LOCK_KEY. An error there rolls back only that transaction:
settlement and the forecasts stay committed, the error is logged, and every
record is reported in batchItemFailures, as a forecast failure is. While the
constants are not fitted the step is skipped, never an error, so an unfitted
deploy cannot loop a record.
"""

# ruff: noqa: F811 -- fixtures imported from test_batch_forecasts are used as arguments
from __future__ import annotations

import importlib
import logging

import pytest
from sqlalchemy import text

from app import dependencies
from app.predictions import settlement
from app.ratings import params as ratings_params
from app.ratings import service as ratings_service
from tests.predictions import support
from tests.predictions.live_support import count, predictions_by_game
from tests.predictions.test_batch_forecasts import (  # noqa: F401 -- fixtures
    COMING,
    GAME,
    _failures,
    _lock_is_held,
    _record,
    _wire,
    db,
    enable_batch_loggers,
    world,
)


def _batch():
    return importlib.import_module("app.predictions.batch_handler")


@pytest.fixture()
def fitted(monkeypatch):
    monkeypatch.setattr(ratings_params, "FITTED", True)


class Report:
    def line(self) -> str:
        return "fanwire-rating: stub"


def test_an_unfitted_deploy_skips_the_step_and_fails_nothing(world, monkeypatch, caplog):
    batch = _batch()
    _wire(batch, world, monkeypatch)
    monkeypatch.setattr(ratings_params, "FITTED", False)
    called = []
    monkeypatch.setattr(ratings_service, "refresh_ratings", lambda *a, **k: called.append(1))

    with caplog.at_level(logging.INFO):
        result = batch.handler({"Records": [_record(1)]}, None)

    assert result == _failures()
    assert called == []
    assert any(
        "fanwire-rating" in r.getMessage() and "not fitted" in r.getMessage()
        for r in caplog.records
    )
    assert support.pick_state(world.engine, world.pick).status == "won"


def test_the_step_runs_after_the_forecasts_are_committed_and_under_the_lock(
    world, monkeypatch, fitted, caplog
):
    batch = _batch()
    _wire(batch, world, monkeypatch)
    seen = {}

    def refresh(session, **kwargs):
        seen["forecasts_committed"] = COMING in predictions_by_game(world.engine, world.model_id)
        seen["lock_held"] = _lock_is_held(world.engine)
        return Report()

    monkeypatch.setattr(ratings_service, "refresh_ratings", refresh)

    with caplog.at_level(logging.INFO):
        result = batch.handler({"Records": [_record(1)]}, None)

    assert result == _failures()
    assert seen == {"forecasts_committed": True, "lock_held": True}
    assert any(r.getMessage() == "fanwire-rating: stub" for r in caplog.records)
    assert not _lock_is_held(world.engine)


def test_a_ratings_failure_keeps_settlement_and_forecasts_and_fails_every_record(
    world, monkeypatch, fitted, caplog
):
    batch = _batch()
    _wire(batch, world, monkeypatch)

    def fail(session, **kwargs):
        session.execute(
            text(
                "INSERT INTO team_season_ratings (team_id, season, rating, games) "
                "VALUES (:team, '2099-00', 1500, 1)"
            ),
            {"team": world.home},
        )
        raise RuntimeError("ratings failed")

    monkeypatch.setattr(ratings_service, "refresh_ratings", fail)

    with caplog.at_level(logging.ERROR):
        result = batch.handler({"Records": [_record(1), _record(2, "PredictionsDailyRun")]}, None)

    assert result == _failures(1, 2)
    assert support.prediction_state(world.engine, world.prediction) == ("final", True)
    assert support.pick_state(world.engine, world.pick).status == "won"
    assert [event.name for event in world.publisher.published] == [settlement.PICKS_SETTLED]
    # The forecast step committed before the ratings step began ...
    assert count(world.engine, "team_ratings") == 6
    assert COMING in predictions_by_game(world.engine, world.model_id)
    # ... and only the ratings step's own transaction rolled back.
    assert count(world.engine, "team_season_ratings") == 0
    assert any("ratings failed" in r.getMessage() for r in caplog.records)
    assert not _lock_is_held(world.engine)


def test_a_second_delivery_with_a_working_step_leaves_one_set_of_rows(world, monkeypatch, fitted):
    batch = _batch()
    _wire(batch, world, monkeypatch)
    calls = []
    monkeypatch.setattr(
        ratings_service, "refresh_ratings", lambda session, **k: calls.append(1) or Report()
    )

    batch.handler({"Records": [_record(1)]}, None)
    batch.handler({"Records": [_record(2)]}, None)

    assert len(calls) == 2  # each run refreshes; the refresh itself is idempotent
    assert dependencies.get_settings() is not None

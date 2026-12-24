"""PREDICTIONS-010: GET /predictions/model, the featured model's record.

With PREDICTIONS_ENABLED on it answers 200 for guests and signed-in users:
the featured prediction_models row's key, name and description,
mov_formula_verified from its params (null when absent), `backtest` from its
latest prediction_backtests row by ran_at (null when none), and `live` over
its model_predictions rows with status final (home_won not null) only,
computed on read with app.predictions.metrics. `since` is the earliest
computed_at of any of its predictions (null when none); small_sample is true
under 100 games. An empty calibration bin is served with n 0 and
mean_forecast and observed 0.0. No featured model: the all-null body.
`this_season` is the live record of the newest season the model has any
prediction in, alone (ADR 0059), with that season's name.
At most 3 statements, the same for 3 and 300 final predictions.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.dependencies import get_settings
from app.main import app
from app.predictions import metrics
from app.settings import Settings
from tests.predictions import record_support, support

MODEL = "/predictions/model"
_ALL_NULL = {
    "key": None,
    "name": None,
    "description": None,
    "mov_formula_verified": None,
    "backtest": None,
    "live": None,
    "this_season": None,
}
_BODY_KEYS = set(_ALL_NULL)
_BACKTEST_KEYS = {
    "first_season",
    "last_season",
    "games",
    "accuracy",
    "brier",
    "log_loss",
    "calibration",
    "ran_at",
}
_LIVE_KEYS = {"since", "games", "won", "accuracy", "brier", "calibration", "small_sample"}

NOV = datetime(2026, 11, 10, 0, 30, tzinfo=UTC)


def _model(api, *, as_=None) -> dict:
    response = api.get(MODEL, as_=as_)
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == _BODY_KEYS
    return body


def _instant(value: str | None) -> datetime | None:
    return None if value is None else datetime.fromisoformat(value)


def _assert_bins(served: list[dict], bins: list[metrics.CalibrationBin]) -> None:
    expected = record_support.served_bins(bins)
    assert len(served) == len(expected) == 9
    assert served == [pytest.approx(bin_) for bin_ in expected]


# ---------------------------------------------------------------- the switch


def test_flag_off_is_still_404():
    saved = dict(app.dependency_overrides)
    settings = Settings(
        database_url="postgresql+psycopg://unused", _env_file=None, predictions_enabled=False
    )
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        response = TestClient(app).get(MODEL)
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(saved)
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_guest_and_signed_in_see_the_featured_model(reads_world, reads_api):
    user = support.add_member(reads_world.engine, "fan")
    guest = _model(reads_api)
    signed = _model(reads_api, as_=user)
    assert guest == signed
    assert (guest["key"], guest["name"], guest["description"]) == (
        "elo-v1",
        "elo-v1",
        "elo-v1 ratings",
    )
    assert guest["backtest"] is None
    assert guest["mov_formula_verified"] is None


def test_no_featured_model_is_the_all_null_body(reads_world, reads_api):
    record_support.unfeature(reads_world.engine, reads_world.model_id)
    support.add_model(reads_world.engine, "elo-old", featured=False)
    assert _model(reads_api) == _ALL_NULL


@pytest.mark.parametrize("verified", [True, False])
def test_mov_formula_verified_comes_from_the_params(reads_world, reads_api, verified):
    record_support.set_params(
        reads_world.engine, reads_world.model_id, {"k": 20, "mov_formula_verified": verified}
    )
    assert _model(reads_api)["mov_formula_verified"] is verified


# ------------------------------------------------------------------ backtest


def test_backtest_is_the_latest_row_by_ran_at(reads_world, reads_api):
    engine = reads_world.engine
    latest_pairs = [(0.62, True), (0.71, False), (0.95, True), (0.3, False)]
    older_pairs = [(0.6, True)]
    # The latest by ran_at is written first, so it has the lower id.
    record_support.add_backtest(
        engine,
        reads_world.model_id,
        ran_at=datetime(2026, 11, 20, 9, 0, tzinfo=UTC),
        calibration=metrics.calibration(latest_pairs),
        first_season="2014-15",
        last_season="2025-26",
        games=13950,
        accuracy="0.6612",
        brier="0.2101",
        log_loss="0.6050",
    )
    record_support.add_backtest(
        engine,
        reads_world.model_id,
        ran_at=datetime(2026, 11, 1, 9, 0, tzinfo=UTC),
        calibration=metrics.calibration(older_pairs),
        games=1,
        accuracy="0.5000",
    )
    # Another, non-featured model's row is newer still and never shown.
    other = support.add_model(engine, "elo-old", featured=False)
    record_support.add_backtest(
        engine,
        other,
        ran_at=datetime(2026, 11, 30, 9, 0, tzinfo=UTC),
        calibration=metrics.calibration(older_pairs),
        games=2,
    )

    backtest = _model(reads_api)["backtest"]
    assert set(backtest) == _BACKTEST_KEYS
    assert (backtest["first_season"], backtest["last_season"], backtest["games"]) == (
        "2014-15",
        "2025-26",
        13950,
    )
    assert backtest["accuracy"] == 0.6612
    assert backtest["brier"] == pytest.approx(0.2101)
    assert backtest["log_loss"] == pytest.approx(0.6050)
    assert _instant(backtest["ran_at"]) == datetime(2026, 11, 20, 9, 0, tzinfo=UTC)
    _assert_bins(backtest["calibration"], metrics.calibration(latest_pairs))


def test_a_stored_backtests_empty_bins_are_served_as_zeros(reads_world, reads_api):
    # One game, in the 0.70-0.75 bin: the other eight are stored with null means.
    bins = metrics.calibration([(0.72, True)])
    assert [b.n for b in bins] == [0, 0, 0, 0, 1, 0, 0, 0, 0]
    record_support.add_backtest(
        reads_world.engine,
        reads_world.model_id,
        ran_at=datetime(2026, 11, 20, tzinfo=UTC),
        calibration=bins,
    )
    served = _model(reads_api)["backtest"]["calibration"]
    _assert_bins(served, bins)
    empty = [b for b in served if b["n"] == 0]
    assert len(empty) == 8
    assert all(b["mean_forecast"] == 0.0 and b["observed"] == 0.0 for b in empty)


# ---------------------------------------------------------------------- live


def test_live_counts_only_the_featured_models_final_rows(reads_world, reads_api):
    engine, world = reads_world.engine, reads_world
    other = support.add_model(engine, "elo-old", featured=False)
    final = [("0.7000", True), ("0.5000", False), ("0.4000", True)]
    for n, (prob, home_won) in enumerate(final):
        record_support.predict(
            engine,
            world,
            prob=prob,
            home_won=home_won,
            tipoff_at=datetime(2026, 11, 10 + n, 0, 30, tzinfo=UTC),
            computed_at=datetime(2026, 11, 5, 15, 0, tzinfo=UTC),
        )
    for n in range(2):
        record_support.predict(
            engine,
            world,
            prob="0.9000",
            status="open",
            tipoff_at=datetime(2026, 12, 10 + n, 0, 30, tzinfo=UTC),
            computed_at=datetime(2026, 11, 28, 15, 0, tzinfo=UTC),
        )
    # The earliest computed_at of the model is a void row's: `since` takes any status.
    record_support.predict(
        engine,
        world,
        prob="0.9000",
        status="void",
        tipoff_at=datetime(2026, 10, 25, 0, 30, tzinfo=UTC),
        computed_at=datetime(2026, 10, 2, 15, 0, tzinfo=UTC),
    )
    record_support.predict(
        engine,
        world,
        prob="0.1000",
        status="void",
        tipoff_at=datetime(2026, 10, 26, 0, 30, tzinfo=UTC),
        computed_at=datetime(2026, 10, 3, 15, 0, tzinfo=UTC),
    )
    # Another model's final row, computed earlier still, counts for nothing.
    record_support.predict(
        engine,
        world,
        prob="0.9000",
        home_won=False,
        tipoff_at=datetime(2026, 11, 9, 0, 30, tzinfo=UTC),
        computed_at=datetime(2026, 9, 1, 15, 0, tzinfo=UTC),
        model_id=other,
    )

    live = _model(reads_api)["live"]
    pairs = [(0.7, True), (0.5, False), (0.4, True)]
    assert set(live) == _LIVE_KEYS
    assert live["games"] == 3
    # 1 + 0.5 (exactly 0.5 is half) + 0.
    assert live["won"] == pytest.approx(1.5)
    assert live["accuracy"] == round(metrics.accuracy(pairs), 4) == 0.5
    assert live["brier"] == pytest.approx(metrics.brier(pairs))
    _assert_bins(live["calibration"], metrics.calibration(pairs))
    assert live["small_sample"] is True
    assert _instant(live["since"]) == datetime(2026, 10, 2, 15, 0, tzinfo=UTC)


def test_live_with_no_final_rows_is_an_empty_record(reads_world, reads_api):
    record_support.predict(
        reads_world.engine,
        reads_world,
        prob="0.6000",
        status="open",
        tipoff_at=datetime(2026, 12, 10, 0, 30, tzinfo=UTC),
        computed_at=datetime(2026, 11, 28, 15, 0, tzinfo=UTC),
    )
    live = _model(reads_api)["live"]
    assert live["games"] == 0
    assert live["won"] == 0
    assert live["accuracy"] is None
    assert live["brier"] is None
    assert live["small_sample"] is True
    assert _instant(live["since"]) == datetime(2026, 11, 28, 15, 0, tzinfo=UTC)
    _assert_bins(live["calibration"], metrics.calibration([]))
    assert all(
        (b["n"], b["mean_forecast"], b["observed"]) == (0, 0.0, 0.0) for b in live["calibration"]
    )


def test_live_since_is_null_with_no_predictions(reads_world, reads_api):
    live = _model(reads_api)["live"]
    assert live["since"] is None
    assert live["games"] == 0
    assert live["small_sample"] is True


def test_small_sample_is_true_at_99_games_and_false_at_100(reads_world, reads_api):
    engine, world = reads_world.engine, reads_world
    record_support.predict_many(engine, world, n=99, prob="0.6000", home_won=True, tipoff_at=NOV)
    live = _model(reads_api)["live"]
    assert (live["games"], live["small_sample"]) == (99, True)

    record_support.predict(engine, world, prob="0.6000", home_won=True, tipoff_at=NOV)
    live = _model(reads_api)["live"]
    assert (live["games"], live["small_sample"]) == (100, False)
    assert live["won"] == pytest.approx(100.0)
    assert live["accuracy"] == 1.0


# --------------------------------------------------------------- this season


def test_this_season_counts_the_newest_seasons_final_rows_only(reads_world, reads_api):
    engine, world = reads_world.engine, reads_world
    record_support.predict_many(
        engine, world, n=4, prob="0.8000", home_won=False, tipoff_at=NOV, season="2025-26"
    )
    for prob, home_won in (("0.7000", True), ("0.5000", False), ("0.4000", True)):
        record_support.predict(engine, world, prob=prob, home_won=home_won, tipoff_at=NOV)

    body = _model(reads_api)
    record = body["this_season"]
    pairs = [(0.7, True), (0.5, False), (0.4, True)]
    assert set(record) == {"season", "games", "won", "accuracy", "calibration", "small_sample"}
    assert record["season"] == "2026-27"
    assert record["games"] == 3
    assert record["won"] == pytest.approx(1.5)
    assert record["accuracy"] == 0.5
    assert record["small_sample"] is True
    _assert_bins(record["calibration"], metrics.calibration(pairs))
    # The record since launch still counts both seasons.
    assert body["live"]["games"] == 7


def test_a_new_season_starts_at_zero_with_its_first_open_prediction(reads_world, reads_api):
    engine, world = reads_world.engine, reads_world
    record_support.predict_many(
        engine, world, n=2, prob="0.8000", home_won=True, tipoff_at=NOV, season="2025-26"
    )
    record_support.predict(engine, world, prob="0.6000", status="open", tipoff_at=NOV)

    record = _model(reads_api)["this_season"]
    assert (record["season"], record["games"], record["accuracy"]) == ("2026-27", 0, None)


def test_this_season_is_null_with_no_predictions(reads_world, reads_api):
    assert _model(reads_api)["this_season"] is None


# --------------------------------------------------------------- statements


def test_the_record_issues_the_same_statements_for_3_and_300_games(reads_world, reads_api):
    engine, world = reads_world.engine, reads_world
    record_support.add_backtest(
        engine,
        world.model_id,
        ran_at=datetime(2026, 11, 20, tzinfo=UTC),
        calibration=metrics.calibration([(0.6, True)]),
    )
    record_support.predict_many(engine, world, n=2, prob="0.6000", status="open", tipoff_at=NOV)
    record_support.predict_many(engine, world, n=3, prob="0.6000", home_won=True, tipoff_at=NOV)
    few, few_count = reads_api.count(MODEL)

    record_support.predict_many(engine, world, n=297, prob="0.4000", home_won=True, tipoff_at=NOV)
    many, many_count = reads_api.count(MODEL)

    assert few.status_code == many.status_code == 200
    assert few.json()["backtest"] is not None
    assert (few.json()["live"]["games"], many.json()["live"]["games"]) == (3, 300)
    assert few_count == many_count
    assert few_count <= 3

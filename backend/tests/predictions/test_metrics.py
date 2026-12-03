"""PREDICTIONS-008: app.predictions.metrics, pure functions over
`(home_win_prob, home_won)` pairs.

Every known answer is a literal with its arithmetic beside it:
  accuracy  1 when the side above 0.5 won, 0 when it lost, 0.5 at p = 0.5
  brier     mean of (p - y) ** 2
  log_loss  mean of -(y ln p + (1 - y) ln(1 - p)), p clipped to [1e-15, 1 - 1e-15]
  calibration on the favourite's side, q = round(max(p, 1 - p), 4)
4-place values are compared with pytest.approx(x, abs=5e-5).
"""

from __future__ import annotations

import dataclasses

import pytest

from app.predictions import metrics
from app.predictions.metrics import CalibrationBin

# [(0.8, True), (0.3, True), (0.5, False), (0.6, False)]
SET = [(0.8, True), (0.3, True), (0.5, False), (0.6, False)]

BIN_EDGES = [
    (0.50, 0.55),
    (0.55, 0.60),
    (0.60, 0.65),
    (0.65, 0.70),
    (0.70, 0.75),
    (0.75, 0.80),
    (0.80, 0.85),
    (0.85, 0.90),
    (0.90, 1.00),
]


def _approx(value: float) -> object:
    return pytest.approx(value, abs=5e-5)


def _bins(pairs: list[tuple[float, bool]]) -> dict[tuple[float, float], CalibrationBin]:
    """calibration(pairs) keyed by (low, high) rounded to 2 places."""
    return {(round(b.low, 2), round(b.high, 2)): b for b in metrics.calibration(pairs)}


# --- accuracy, brier, log_loss, home_win_rate ----------------------------------


def test_accuracy_gives_half_credit_at_exactly_one_half():
    # 0.8 home won: 1; 0.3 (away favoured) home won: 0; 0.5: 0.5;
    # 0.6 home lost: 0. (1 + 0 + 0.5 + 0) / 4 = 0.375
    assert metrics.accuracy(SET) == pytest.approx(0.375)


def test_brier_is_the_mean_squared_error():
    # (0.04 + 0.49 + 0.25 + 0.36) / 4 = 0.285
    assert metrics.brier(SET) == pytest.approx(0.285)


def test_log_loss_is_the_mean_negative_log_likelihood():
    # (0.2231 + 1.2040 + 0.6931 + 0.9163) / 4 = 0.7591
    assert metrics.log_loss(SET) == _approx(0.7591)


def test_home_win_rate_and_its_baseline_brier():
    # 2 home wins of 4 = 0.5; baseline Brier h (1 - h) = 0.25
    h = metrics.home_win_rate(SET)
    assert h == pytest.approx(0.5)
    assert h is not None
    assert h * (1 - h) == pytest.approx(0.25)


def test_log_loss_clips_a_certain_forecast_that_lost():
    # p = 1.0 clipped to 1 - 1e-15: -ln(1e-15) = 34.5388
    value = metrics.log_loss([(1.0, False)])
    assert value is not None
    assert value == pytest.approx(34.54, abs=0.01)


def test_log_loss_clips_a_zero_forecast_that_won():
    value = metrics.log_loss([(0.0, True)])
    assert value == pytest.approx(34.54, abs=0.01)


@pytest.mark.parametrize(
    "function",
    [
        metrics.accuracy,
        metrics.brier,
        metrics.log_loss,
        metrics.home_win_rate,
    ],
)
def test_each_metric_is_none_for_an_empty_sequence(function):
    assert function([]) is None


# --- calibration ---------------------------------------------------------------


def test_calibration_has_nine_bins_in_order_even_when_empty():
    bins = metrics.calibration([])
    assert [(round(b.low, 2), round(b.high, 2)) for b in bins] == BIN_EDGES
    assert all(isinstance(b, CalibrationBin) for b in bins)
    assert [b.n for b in bins] == [0] * 9
    assert all(b.mean_forecast is None and b.observed is None for b in bins)


def test_calibration_known_answer():
    pairs = [
        (0.62, True),
        (0.58, False),
        (0.40, False),  # the away side at 0.60, which won
        (0.93, True),
        (0.97, True),
        (0.05, False),  # the away side at 0.95, which won
    ]
    bins = metrics.calibration(pairs)
    assert len(bins) == 9
    by_edge = _bins(pairs)

    b = by_edge[(0.55, 0.60)]
    assert (b.n, b.mean_forecast, b.observed) == (1, _approx(0.58), _approx(0.0))
    # (0.62 + 0.60) / 2 = 0.61; both favourites won
    b = by_edge[(0.60, 0.65)]
    assert (b.n, b.mean_forecast, b.observed) == (2, _approx(0.61), _approx(1.0))
    # (0.93 + 0.97 + 0.95) / 3 = 0.95; all three favourites won
    b = by_edge[(0.90, 1.00)]
    assert (b.n, b.mean_forecast, b.observed) == (3, _approx(0.95), _approx(1.0))

    for edge in set(BIN_EDGES) - {(0.55, 0.60), (0.60, 0.65), (0.90, 1.00)}:
        empty = by_edge[edge]
        assert (empty.n, empty.mean_forecast, empty.observed) == (0, None, None)


@pytest.mark.parametrize(
    ("pair", "edge", "mean", "observed"),
    [
        # q = 0.55 is the low edge of 0.55-0.60
        ((0.55, True), (0.55, 0.60), 0.55, 1.0),
        # p = 0.45: the away side at 0.55 (1 - 0.45 rounds to 0.55), home lost
        ((0.45, False), (0.55, 0.60), 0.55, 1.0),
        # q = 0.90 is the low edge of the last bin
        ((0.90, False), (0.90, 1.00), 0.90, 0.0),
        # p = 0.10: the away side at 0.90, home won
        ((0.10, True), (0.90, 1.00), 0.90, 0.0),
        # the last bin is closed at 1.0
        ((1.0, True), (0.90, 1.00), 1.0, 1.0),
        ((0.0, False), (0.90, 1.00), 1.0, 1.0),
        # p = 0.5 lands in the first bin with half an outcome
        ((0.5, True), (0.50, 0.55), 0.5, 0.5),
        ((0.5, False), (0.50, 0.55), 0.5, 0.5),
    ],
)
def test_calibration_edges(pair, edge, mean, observed):
    by_edge = _bins([pair])
    target = by_edge[edge]
    assert (target.n, target.mean_forecast, target.observed) == (
        1,
        _approx(mean),
        _approx(observed),
    )
    assert sum(b.n for b in by_edge.values()) == 1


def test_calibration_bins_on_q_rounded_to_four_places():
    # 0.549996 rounds to 0.55: bin 0.55-0.60, not 0.50-0.55
    by_edge = _bins([(0.549996, True)])
    assert by_edge[(0.55, 0.60)].n == 1
    assert by_edge[(0.50, 0.55)].n == 0


def test_calibration_bin_is_frozen():
    bin_ = metrics.calibration([(0.62, True)])[2]
    with pytest.raises(dataclasses.FrozenInstanceError):
        bin_.n = 5  # type: ignore[misc]


def test_calibration_bin_as_json_has_the_five_stored_keys():
    bins = metrics.calibration([(0.62, True), (0.40, False)])
    full = bins[2].as_json()
    assert set(full) == {"low", "high", "n", "mean_forecast", "observed"}
    assert full["low"] == pytest.approx(0.60)
    assert full["high"] == pytest.approx(0.65)
    assert full["n"] == 2
    assert full["mean_forecast"] == _approx(0.61)
    assert full["observed"] == _approx(1.0)

    empty = bins[0].as_json()
    assert empty["n"] == 0
    assert empty["mean_forecast"] is None
    assert empty["observed"] is None


def test_calibration_bin_constructs_with_the_five_fields():
    bin_ = CalibrationBin(low=0.5, high=0.55, n=0, mean_forecast=None, observed=None)
    assert [f.name for f in dataclasses.fields(bin_)] == [
        "low",
        "high",
        "n",
        "mean_forecast",
        "observed",
    ]


# --- mean_absolute_error -------------------------------------------------------


def test_mean_absolute_error_known_answer():
    # (|3.5 - 10| + |-2 - -5| + |10 - 4|) / 3 = (6.5 + 3 + 6) / 3 = 5.1667
    value = metrics.mean_absolute_error([(3.5, 10), (-2.0, -5), (10.0, 4)])
    assert value == _approx(5.1667)


def test_mean_absolute_error_is_none_for_an_empty_sequence():
    assert metrics.mean_absolute_error([]) is None

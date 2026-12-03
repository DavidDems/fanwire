"""Forecast metrics: pure functions over `(home_win_prob, home_won)` pairs.

Model-agnostic: the backtest (`app.predictions.backtest`), the stored
backtest row and the live record all score through these, so there is one
copy of each definition. Every function returns None for an empty sequence.

- `accuracy`: 1 when the side above 0.5 won, 0 when it lost, 0.5 when p is
  exactly 0.5 (half credit; not the boards' ghost pick, which takes home).
- `brier`: mean of (p - y) ** 2.
- `log_loss`: mean of -(y ln p + (1 - y) ln(1 - p)), natural log, p clipped
  to [1e-15, 1 - 1e-15] so a certain forecast that lost stays finite.
- `calibration`: 9 bins on the favourite's side, q = max(p, 1 - p) rounded
  to 4 places (the stored numeric(5,4)); the last bin is closed at 1.0.
- `mean_absolute_error`: over `(expected, actual)` pairs (the margin MAE).

See wiki/CodeContext/Modules/0x09b-predictions-model.md "Metrics and the backtest".
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

# log_loss clips p to [LOG_LOSS_EPSILON, 1 - LOG_LOSS_EPSILON].
LOG_LOSS_EPSILON = 1e-15

# Calibration bins work in ten-thousandths: q is rounded to 4 places, so an
# integer count of 1e-4 steps makes every edge exact.
_Q_PLACES = 4
_Q_SCALE = 10**_Q_PLACES
_BIN_FLOOR = 5000  # 0.50
_BIN_WIDTH = 500  # 0.05
_BIN_COUNT = 9  # 0.50-0.55 ... 0.85-0.90, then 0.90-1.00 closed at 1.0

Pair = tuple[float, bool]


@dataclass(frozen=True)
class CalibrationBin:
    """One calibration bin: [low, high) (the last closed at 1.0), its game
    count, and the mean favourite forecast and observed favourite win rate
    (both None when n = 0)."""

    low: float
    high: float
    n: int
    mean_forecast: float | None
    observed: float | None

    def as_json(self) -> dict[str, float | int | None]:
        """The shape `prediction_backtests.calibration` stores."""
        return {
            "low": self.low,
            "high": self.high,
            "n": self.n,
            "mean_forecast": self.mean_forecast,
            "observed": self.observed,
        }


def _mean(values: Sequence[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _favourite_outcome(prob: float, home_won: bool) -> float:
    """1 if the side above 0.5 won, 0 if it lost, 0.5 at exactly 0.5."""
    if prob == 0.5:
        return 0.5
    return 1.0 if (prob > 0.5) == home_won else 0.0


def accuracy(pairs: Sequence[Pair]) -> float | None:
    return _mean([_favourite_outcome(p, won) for p, won in pairs])


def brier(pairs: Sequence[Pair]) -> float | None:
    return _mean([(p - float(won)) ** 2 for p, won in pairs])


def log_loss(pairs: Sequence[Pair]) -> float | None:
    def one(prob: float, won: bool) -> float:
        p = min(max(prob, LOG_LOSS_EPSILON), 1 - LOG_LOSS_EPSILON)
        return -math.log(p) if won else -math.log(1 - p)

    return _mean([one(p, won) for p, won in pairs])


def home_win_rate(pairs: Sequence[Pair]) -> float | None:
    return _mean([float(won) for _, won in pairs])


def calibration(pairs: Sequence[Pair]) -> list[CalibrationBin]:
    """Always the 9 bins, in order; each game counts once, on the
    favourite's side."""
    forecasts: list[list[float]] = [[] for _ in range(_BIN_COUNT)]
    outcomes: list[list[float]] = [[] for _ in range(_BIN_COUNT)]
    for prob, won in pairs:
        steps = round(max(prob, 1 - prob) * _Q_SCALE)
        index = min((steps - _BIN_FLOOR) // _BIN_WIDTH, _BIN_COUNT - 1)
        forecasts[index].append(steps / _Q_SCALE)
        outcomes[index].append(_favourite_outcome(prob, won))
    bins = []
    for index in range(_BIN_COUNT):
        low = _BIN_FLOOR + index * _BIN_WIDTH
        high = _Q_SCALE if index == _BIN_COUNT - 1 else low + _BIN_WIDTH
        bins.append(
            CalibrationBin(
                low=low / _Q_SCALE,
                high=high / _Q_SCALE,
                n=len(forecasts[index]),
                mean_forecast=_mean(forecasts[index]),
                observed=_mean(outcomes[index]),
            )
        )
    return bins


def mean_absolute_error(pairs: Sequence[tuple[float, float]]) -> float | None:
    """Mean of |expected - actual|."""
    return _mean([abs(expected - actual) for expected, actual in pairs])

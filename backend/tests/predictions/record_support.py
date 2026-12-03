"""PREDICTIONS-010 test helpers: model_predictions rows in any status, stored
backtest rows, and the calibration bins as the API serves them.

Rows are inserted directly (the freeze trigger guards UPDATE and DELETE
only), with the normal engine, never the clock engine
(tests/predictions/db_clock.py). Each row gets its own synthetic
nba_game_id, so the one-live-row-per-model-and-game index never collides.
"""

from __future__ import annotations

import itertools
import json
from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import Engine, text

from app.predictions.metrics import CalibrationBin

_GAMES = itertools.count(50_000_001)

_COLUMNS = (
    "model_id, nba_game_id, season, home_team_id, away_team_id, tipoff_at, "
    "home_win_prob, expected_margin, status, home_won, computed_at"
)

_INSERT_ONE = text(
    f"INSERT INTO model_predictions ({_COLUMNS}) VALUES (:model_id, :game, :season, :home, "
    ":away, :tipoff_at, :prob, 2.5, :status, :home_won, :computed_at) RETURNING id"
)

_INSERT_MANY = text(
    f"INSERT INTO model_predictions ({_COLUMNS}) "
    "SELECT :model_id, CAST(:first AS bigint) + g, :season, :home, :away, :tipoff_at, "
    ":prob, 2.5, :status, :home_won, :computed_at FROM generate_series(0, :n - 1) AS g"
)


def _games(n: int) -> int:
    first = next(_GAMES)
    for _ in range(n - 1):
        next(_GAMES)
    return first


def predict(
    engine: Engine,
    world: Any,
    *,
    prob: str,
    tipoff_at: datetime,
    status: str = "final",
    home_won: bool | None = None,
    season: str = "2026-27",
    computed_at: datetime | None = None,
    model_id: int | None = None,
) -> int:
    """One model_predictions row (the world's featured model unless
    `model_id`); computed_at defaults to a day before tip-off."""
    with engine.begin() as conn:
        return conn.execute(
            _INSERT_ONE,
            {
                "model_id": world.model_id if model_id is None else model_id,
                "game": _games(1),
                "season": season,
                "home": world.home,
                "away": world.away,
                "tipoff_at": tipoff_at,
                "prob": Decimal(prob),
                "status": status,
                "home_won": home_won,
                "computed_at": computed_at or tipoff_at - timedelta(days=1),
            },
        ).scalar_one()


def predict_many(
    engine: Engine,
    world: Any,
    *,
    n: int,
    prob: str,
    tipoff_at: datetime,
    status: str = "final",
    home_won: bool | None = None,
    season: str = "2026-27",
    model_id: int | None = None,
) -> None:
    """`n` identical rows of one status in one statement, each on its own game."""
    with engine.begin() as conn:
        conn.execute(
            _INSERT_MANY,
            {
                "model_id": world.model_id if model_id is None else model_id,
                "first": _games(n),
                "season": season,
                "home": world.home,
                "away": world.away,
                "tipoff_at": tipoff_at,
                "prob": Decimal(prob),
                "status": status,
                "home_won": home_won,
                "computed_at": tipoff_at - timedelta(days=1),
                "n": n,
            },
        )


def add_backtest(
    engine: Engine,
    model_id: int,
    *,
    ran_at: datetime,
    calibration: Sequence[CalibrationBin],
    first_season: str = "2014-15",
    last_season: str = "2025-26",
    games: int = 14000,
    accuracy: str = "0.6543",
    brier: str = "0.2134",
    log_loss: str = "0.6123",
) -> None:
    """A prediction_backtests row; calibration stored as live.py stores it
    (a list of CalibrationBin.as_json(), null means when n = 0)."""
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO prediction_backtests (model_id, first_season, last_season, games, "
                "accuracy, brier, log_loss, calibration, code_ref, ran_at) VALUES (:m, :f, :l, "
                ":g, :a, :b, :ll, CAST(:c AS jsonb), 'abc123', :r)"
            ),
            {
                "m": model_id,
                "f": first_season,
                "l": last_season,
                "g": games,
                "a": Decimal(accuracy),
                "b": Decimal(brier),
                "ll": Decimal(log_loss),
                "c": json.dumps([bin_.as_json() for bin_ in calibration]),
                "r": ran_at,
            },
        )


def set_params(engine: Engine, model_id: int, params: dict[str, Any]) -> None:
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE prediction_models SET params = CAST(:p AS jsonb) WHERE id = :id"),
            {"p": json.dumps(params), "id": model_id},
        )


def unfeature(engine: Engine, model_id: int) -> None:
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE prediction_models SET featured = false WHERE id = :id"), {"id": model_id}
        )


def served_bins(bins: Sequence[CalibrationBin]) -> list[dict[str, float | int]]:
    """The bins as the API serves them: an empty bin's mean_forecast and
    observed are 0.0 (the schema's floats are not nullable; the page shows
    "-" when n = 0)."""
    return [
        {
            "low": bin_.low,
            "high": bin_.high,
            "n": bin_.n,
            "mean_forecast": 0.0 if bin_.mean_forecast is None else bin_.mean_forecast,
            "observed": 0.0 if bin_.observed is None else bin_.observed,
        }
        for bin_ in bins
    ]

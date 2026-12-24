"""The featured model's record (ADR 0039 items 3-4): GET /predictions/model.

Two records, never merged. `backtest` is the latest stored
prediction_backtests row by ran_at (this never runs a backtest); `live` is
computed on read with app.predictions.metrics over the model's frozen,
final predictions only (status final, home_won set), and `this_season` is
the same over the newest season the model has predicted (ADR 0059), so a new
season starts at zero games with its first prediction. `since` is the
earliest computed_at of any of its predictions; `small_sample` is true
under SMALL_SAMPLE games.

Three statements whatever the number of predictions: the featured model
with its earliest computed_at and newest season, its latest backtest, and the
final rows' three columns.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.predictions import metrics
from app.predictions.models import Backtest, ModelPrediction, ModelVersion
from app.predictions.schemas import (
    BacktestOut,
    CalibrationBinOut,
    LiveRecordOut,
    PredictionModelOut,
    SeasonRecordOut,
)

#: A live record under this many games says so (ADR 0039 item 4).
SMALL_SAMPLE = 100

NO_FEATURED_MODEL = PredictionModelOut(
    key=None,
    name=None,
    description=None,
    mov_formula_verified=None,
    backtest=None,
    live=None,
    this_season=None,
)


def _bin_out(bin_: Mapping[str, Any]) -> CalibrationBinOut:
    """One bin as served: an empty bin's null means are 0.0 (the page shows
    "-" when n is 0)."""
    mean_forecast = bin_["mean_forecast"]
    observed = bin_["observed"]
    return CalibrationBinOut(
        low=bin_["low"],
        high=bin_["high"],
        n=bin_["n"],
        mean_forecast=0.0 if mean_forecast is None else mean_forecast,
        observed=0.0 if observed is None else observed,
    )


def _bins_out(bins: Iterable[Mapping[str, Any]]) -> list[CalibrationBinOut]:
    return [_bin_out(bin_) for bin_ in bins]


def _backtest(session: Session, model_id: int) -> BacktestOut | None:
    """The model's latest stored backtest by ran_at, or None. One statement."""
    row = session.scalars(
        select(Backtest)
        .where(Backtest.model_id == model_id)
        .order_by(Backtest.ran_at.desc(), Backtest.id.desc())
        .limit(1)
    ).one_or_none()
    if row is None:
        return None
    return BacktestOut(
        first_season=row.first_season,
        last_season=row.last_season,
        games=row.games,
        accuracy=float(row.accuracy),
        brier=float(row.brier),
        log_loss=float(row.log_loss),
        calibration=_bins_out(row.calibration),
        ran_at=row.ran_at,
    )


def _final_pairs(session: Session, model_id: int) -> list[tuple[str, metrics.Pair]]:
    """Each of the model's final predictions, with its season. One statement."""
    return [
        (season, (float(prob), bool(home_won)))
        for season, prob, home_won in session.execute(
            select(
                ModelPrediction.season, ModelPrediction.home_win_prob, ModelPrediction.home_won
            ).where(
                ModelPrediction.model_id == model_id,
                ModelPrediction.status == "final",
                ModelPrediction.home_won.is_not(None),
            )
        )
    ]


def _won(pairs: Sequence[metrics.Pair]) -> float:
    """The favourite's wins, a 0.5 forecast counting as half: always a whole
    number of halves, so rounded to one to drop the float error."""
    accuracy = metrics.accuracy(pairs)
    return 0.0 if accuracy is None else round(accuracy * len(pairs) * 2) / 2


def _live(pairs: Sequence[metrics.Pair], since: datetime | None) -> LiveRecordOut:
    return LiveRecordOut(
        since=since,
        games=len(pairs),
        won=_won(pairs),
        accuracy=metrics.accuracy(pairs),
        brier=metrics.brier(pairs),
        calibration=_bins_out(bin_.as_json() for bin_ in metrics.calibration(pairs)),
        small_sample=len(pairs) < SMALL_SAMPLE,
    )


def _season(pairs: Sequence[metrics.Pair], season: str) -> SeasonRecordOut:
    return SeasonRecordOut(
        season=season,
        games=len(pairs),
        won=_won(pairs),
        accuracy=metrics.accuracy(pairs),
        calibration=_bins_out(bin_.as_json() for bin_ in metrics.calibration(pairs)),
        small_sample=len(pairs) < SMALL_SAMPLE,
    )


def model_record(session: Session) -> PredictionModelOut:
    """The featured model and its records; the all-null body when no
    model is featured."""
    earliest = (
        select(func.min(ModelPrediction.computed_at))
        .where(ModelPrediction.model_id == ModelVersion.id)
        .scalar_subquery()
    )
    newest_season = (
        select(func.max(ModelPrediction.season))
        .where(ModelPrediction.model_id == ModelVersion.id)
        .scalar_subquery()
    )
    featured = session.execute(
        select(
            ModelVersion.id,
            ModelVersion.key,
            ModelVersion.name,
            ModelVersion.description,
            ModelVersion.params,
            earliest,
            newest_season,
        ).where(ModelVersion.featured)
    ).one_or_none()
    if featured is None:
        return NO_FEATURED_MODEL
    model_id, key, name, description, params, since, season = featured
    finals = _final_pairs(session, model_id)
    verified = params.get("mov_formula_verified")
    return PredictionModelOut(
        key=key,
        name=name,
        description=description,
        mov_formula_verified=verified if isinstance(verified, bool) else None,
        backtest=_backtest(session, model_id),
        live=_live([pair for _, pair in finals], since),
        this_season=None
        if season is None
        else _season([pair for played, pair in finals if played == season], season),
    )

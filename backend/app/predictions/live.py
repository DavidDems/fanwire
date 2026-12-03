"""The live run of every `live` prediction model (PREDICTIONS-009, ADR 0039).

`refresh_forecasts` is the PredictionsBatch's model step, after settlement:
for each `prediction_models` row with status `live` it

1. replays every final game since REPLAY_FROM_SEASON (the replay is the
   truth; `team_ratings` is a cache of it): new rows are appended, and when
   a stored row no longer matches the replay at the column's scale, or its
   game is no longer replayed, the model's whole set is rewritten;
2. stores the model's one `prediction_backtests` row on its first run with
   scored games;
3. upserts an `open` `model_predictions` row for every game whose tip-off
   (the pick lock, `service.lock_at`) is in (now, now + FORECAST_WINDOW],
   never writing a row whose stored tip-off has passed: the trigger would
   refuse it, and ADR 0039 item 1 forbids it.

The statement count does not grow with the number of games: one read of the
window's existing rows, then batched writes. It does not commit; the caller
owns the transaction. Games are read only through app.events.service.
See wiki/CodeContext/Modules/0x09b-predictions-model.md "The live run".
"""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import delete, insert, select, update
from sqlalchemy.orm import Session

from app.events.service import FinalGame, UpcomingGame, final_games, upcoming_games
from app.predictions.backtest import (
    FIRST_SCORED_SEASON,
    LAST_SCORED_SEASON,
    REPLAY_FROM_SEASON,
    BacktestModel,
    run_backtest,
)
from app.predictions.forecasting.base import Forecast, RatedGame
from app.predictions.forecasting.registry import MODELS
from app.predictions.models import Backtest, ModelPrediction, ModelVersion
from app.predictions.models import TeamRating as TeamRatingRow
from app.predictions.service import lock_at

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

#: A game is forecast when now < tip-off <= now + FORECAST_WINDOW.
FORECAST_WINDOW = timedelta(days=7)
# upcoming_games compares naive US Eastern wall times; read a day wider on
# each side so no DST hour can drop a game, then filter on the instant.
_READ_MARGIN = timedelta(days=1)

# The numeric columns' scales.
_RATING = Decimal("0.01")
_PROBABILITY = Decimal("0.0001")
_MARGIN = Decimal("0.1")
_METRIC = Decimal("0.0001")


@dataclass(frozen=True)
class ForecastRunReport:
    """One live model's run."""

    model_key: str
    games_replayed: int
    ratings_written: int
    ratings_rewritten: bool
    backtest_stored: bool
    inserted: int
    refreshed: int
    unchanged: int
    skipped_locked: int

    def line(self) -> str:
        """The report as one log line, starting with the model key."""
        return (
            f"{self.model_key}: {self.games_replayed} games replayed, "
            f"{self.ratings_written} ratings written"
            f"{' (rewritten)' if self.ratings_rewritten else ''}, "
            f"backtest {'stored' if self.backtest_stored else 'not stored'}, "
            f"forecasts {self.inserted} inserted, {self.refreshed} refreshed, "
            f"{self.unchanged} unchanged, {self.skipped_locked} skipped (locked)"
        )


def _quantize(value: float, step: Decimal) -> Decimal:
    return Decimal(repr(value)).quantize(step, rounding=ROUND_HALF_UP)


def _code_ref(cls: type) -> str:
    return f"{cls.__module__}.{cls.__qualname__}"


def refresh_forecasts(session: Session, *, now: datetime) -> list[ForecastRunReport]:
    """Run every live model; one report each, in model id order. Raises
    LookupError when a live model's key is not in the registry."""
    if now.tzinfo is None:
        raise ValueError("now must be an aware datetime")
    rows = session.execute(
        select(ModelVersion.id, ModelVersion.key)
        .where(ModelVersion.status == "live")
        .order_by(ModelVersion.id)
    ).all()
    missing = [row.key for row in rows if row.key not in MODELS]
    if missing:
        raise LookupError(f"live prediction model(s) not in the registry: {', '.join(missing)}")
    if not rows:
        return []

    games = final_games(session, REPLAY_FROM_SEASON)
    window = [
        game
        for game in upcoming_games(
            session, now - _READ_MARGIN, now + FORECAST_WINDOW + _READ_MARGIN
        )
        if now < lock_at(game) <= now + FORECAST_WINDOW
    ]
    return [_run_model(session, row.id, row.key, games, window, now) for row in rows]


def _run_model(
    session: Session,
    model_id: int,
    key: str,
    games: Sequence[FinalGame],
    window: Sequence[UpcomingGame],
    now: datetime,
) -> ForecastRunReport:
    cls = MODELS[key]
    model = cls()
    ratings = model.replay(games)
    written, rewritten = _store_ratings(session, model_id, key, games, ratings.games)
    backtest_stored = _store_backtest(session, model_id, key, model, cls, games, now)
    forecasts = {game.nba_game_id: model.predict(game, ratings) for game in window}
    inserted, refreshed, unchanged, skipped = _upsert_predictions(
        session, model_id, key, window, forecasts, now
    )
    return ForecastRunReport(
        model_key=key,
        games_replayed=len(ratings.games),
        ratings_written=written,
        ratings_rewritten=rewritten,
        backtest_stored=backtest_stored,
        inserted=inserted,
        refreshed=refreshed,
        unchanged=unchanged,
        skipped_locked=skipped,
    )


# ------------------------------------------------------------------ team_ratings

_RatingKey = tuple[int, int]  # (nba_game_id, team_id)
_RatingValue = tuple[date, str, Decimal, Decimal]  # game_date, season, before, after


def _replayed_ratings(
    games: Sequence[FinalGame], rated: Sequence[RatedGame]
) -> dict[_RatingKey, _RatingValue]:
    """The rows the replay implies, in replay order, at the column's scale."""
    dates = {game.nba_game_id: game.date.date() for game in games}
    expected: dict[_RatingKey, _RatingValue] = {}
    for game in rated:
        game_date = dates[game.nba_game_id]
        for team_id, before, after in (
            (game.home_team_id, game.home_before, game.home_after),
            (game.away_team_id, game.away_before, game.away_after),
        ):
            expected[(game.nba_game_id, team_id)] = (
                game_date,
                game.season,
                _quantize(before, _RATING),
                _quantize(after, _RATING),
            )
    return expected


def _store_ratings(
    session: Session,
    model_id: int,
    key: str,
    games: Sequence[FinalGame],
    rated: Sequence[RatedGame],
) -> tuple[int, bool]:
    """Append the rows not stored yet, or rewrite the model's set when the
    past changed. Returns (rows written, rewritten)."""
    expected = _replayed_ratings(games, rated)
    stored: dict[_RatingKey, _RatingValue] = {
        (row.nba_game_id, row.team_id): (
            row.game_date,
            row.season,
            row.rating_before,
            row.rating_after,
        )
        for row in session.execute(
            select(
                TeamRatingRow.nba_game_id,
                TeamRatingRow.team_id,
                TeamRatingRow.game_date,
                TeamRatingRow.season,
                TeamRatingRow.rating_before,
                TeamRatingRow.rating_after,
            ).where(TeamRatingRow.model_id == model_id)
        )
    }

    # Each stored row that differs: (game date, nba_game_id, why).
    differences = [
        (stored_value[0], k[0], "changed" if k in expected else "no longer replayed")
        for k, stored_value in stored.items()
        if expected.get(k) != stored_value
    ]
    if differences:
        game_date, nba_game_id, why = min(differences)
        logger.warning(
            "team_ratings of %s differ from the replay from game %d on %s (%s); rewriting %d rows",
            key,
            nba_game_id,
            game_date.isoformat(),
            why,
            len(expected),
        )
        session.execute(delete(TeamRatingRow).where(TeamRatingRow.model_id == model_id))
        new = list(expected.items())
        rewritten = True
    else:
        new = [(k, value) for k, value in expected.items() if k not in stored]
        rewritten = False

    if new:
        session.execute(
            insert(TeamRatingRow),
            [
                {
                    "model_id": model_id,
                    "nba_game_id": nba_game_id,
                    "team_id": team_id,
                    "game_date": game_date,
                    "season": season,
                    "rating_before": before,
                    "rating_after": after,
                }
                for (nba_game_id, team_id), (game_date, season, before, after) in new
            ],
        )
    return len(new), rewritten


# ---------------------------------------------------------------- backtest row


def _store_backtest(
    session: Session,
    model_id: int,
    key: str,
    model: BacktestModel,
    cls: type,
    games: Sequence[FinalGame],
    now: datetime,
) -> bool:
    """Store the model's backtest row when it has none and games are scored."""
    has_row = session.execute(
        select(Backtest.id).where(Backtest.model_id == model_id).limit(1)
    ).first()
    if has_row is not None:
        return False
    overall = run_backtest(model, games).overall
    if overall.games == 0:
        logger.info(
            "backtest of %s not stored: no games of %s to %s are stored yet",
            key,
            FIRST_SCORED_SEASON,
            LAST_SCORED_SEASON,
        )
        return False
    assert overall.accuracy is not None and overall.brier is not None
    assert overall.log_loss is not None  # set whenever games > 0
    session.execute(
        insert(Backtest).values(
            model_id=model_id,
            first_season=FIRST_SCORED_SEASON,
            last_season=LAST_SCORED_SEASON,
            games=overall.games,
            accuracy=_quantize(overall.accuracy, _METRIC),
            brier=_quantize(overall.brier, _METRIC),
            log_loss=_quantize(overall.log_loss, _METRIC),
            calibration=[bin_.as_json() for bin_ in overall.calibration],
            code_ref=_code_ref(cls),
            ran_at=now,
        )
    )
    return True


# ------------------------------------------------------------------ predictions


# The columns a refresh compares and rewrites (with computed_at).
_FORECAST_COLUMNS = (
    "season",
    "home_team_id",
    "away_team_id",
    "tipoff_at",
    "home_win_prob",
    "expected_margin",
    "inputs",
)


def _forecast_values(game: UpcomingGame, forecast: Forecast) -> dict[str, Any]:
    """_FORECAST_COLUMNS as they are stored (and read back)."""
    return {
        "season": game.season,
        "home_team_id": game.home_team_id,
        "away_team_id": game.away_team_id,
        "tipoff_at": lock_at(game),
        "home_win_prob": _quantize(forecast.home_win_prob, _PROBABILITY),
        "expected_margin": _quantize(forecast.expected_margin, _MARGIN),
        "inputs": json.loads(json.dumps(dict(forecast.inputs))),
    }


def _upsert_predictions(
    session: Session,
    model_id: int,
    key: str,
    window: Sequence[UpcomingGame],
    forecasts: Mapping[int, Forecast],
    now: datetime,
) -> tuple[int, int, int, int]:
    """Returns (inserted, refreshed, unchanged, skipped_locked)."""
    if not window:
        return 0, 0, 0, 0
    existing = {
        row.nba_game_id: row
        for row in session.execute(
            select(
                ModelPrediction.id,
                ModelPrediction.nba_game_id,
                ModelPrediction.status,
                *(getattr(ModelPrediction, name) for name in _FORECAST_COLUMNS),
            ).where(
                ModelPrediction.model_id == model_id,
                ModelPrediction.status != "void",
                ModelPrediction.nba_game_id.in_([game.nba_game_id for game in window]),
            )
        )
    }

    inserts: list[dict[str, Any]] = []
    updates: list[dict[str, Any]] = []
    unchanged = skipped = 0
    for game in window:
        values = _forecast_values(game, forecasts[game.nba_game_id])
        row = existing.get(game.nba_game_id)
        if row is None:
            inserts.append(
                {
                    "model_id": model_id,
                    "nba_game_id": game.nba_game_id,
                    "expected_total": None,
                    "computed_at": now,
                    "status": "open",
                    **values,
                }
            )
        elif row.tipoff_at <= now or row.status != "open":
            skipped += 1
            logger.warning(
                "prediction of %s for game %d (%s, stored tip-off %s) is locked; not written",
                key,
                game.nba_game_id,
                row.status,
                row.tipoff_at.isoformat(),
            )
        elif all(getattr(row, name) == values[name] for name in _FORECAST_COLUMNS):
            unchanged += 1
        else:
            updates.append({"id": row.id, "computed_at": now, **values})

    if inserts:
        session.execute(insert(ModelPrediction), inserts)
    if updates:
        session.execute(update(ModelPrediction), updates)
    return len(inserts), len(updates), unchanged, skipped

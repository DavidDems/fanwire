"""predictions/ business logic: the tip-off lock, pick writes and account removal.

Games are read only through app.events.service (game_outcomes and its
dataclasses), never app.events.models (the connection rule). Every lock is
against the database clock: the statements compare now() with the lock, never
a Python datetime, and never CURRENT_TIMESTAMP.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import RowMapping, delete, select, text
from sqlalchemy.orm import Session

from app.events.service import EASTERN, GameOutcome, ScheduledOutcome, UpcomingGame
from app.predictions.models import LedgerEntry, ModelPrediction, ModelVersion, Pick
from app.predictions.scoring import SCORING_RULE

_ONE = Decimal(1)


def lock_at(game: GameOutcome | UpcomingGame) -> datetime:
    """When picks on `game` lock: its starts_at, an aware UTC instant.

    For a time-TBD game that is 00:00 US Eastern on its date, which
    EVENTS-023 already made its starts_at. Locking a TBD game at the start
    of its day is ADR 0039 item 2's rule, deliberately early: do not
    "fix" it to a later guess of the tip-off.
    """
    return game.starts_at


def _featured_prediction(session: Session, nba_game_id: int) -> tuple[int, Decimal] | None:
    """The featured model's non-void prediction for the game, as (id,
    home_win_prob), or None. One statement."""
    row = session.execute(
        select(ModelPrediction.id, ModelPrediction.home_win_prob)
        .join(ModelVersion, ModelVersion.id == ModelPrediction.model_id)
        .where(
            ModelVersion.featured,
            ModelPrediction.nba_game_id == nba_game_id,
            ModelPrediction.status != "void",
        )
    ).one_or_none()
    return None if row is None else (row.id, row.home_win_prob)


# The pick write and its lock in one statement (ADR 0039 item 2). The
# ON CONFLICT predicate is how Postgres infers the partial unique index
# ux_picks_user_game_live, so a void pick never blocks a new one. The two
# nullable parameters are cast: an untyped NULL in a SELECT list resolves to
# text. updated_at is set here and nowhere else (the limiter counts it).
_WRITE_PICK = text(
    "INSERT INTO picks (user_id, nba_game_id, season, game_date, picked_side, picked_team_id, "
    "model_prediction_id, model_prob, points_if_correct, status, created_at, updated_at) "
    "SELECT :user_id, :nba_game_id, :season, :game_date, :side, :team_id, "
    "CAST(:prediction_id AS bigint), CAST(:model_prob AS numeric(5,4)), :points, 'open', "
    "now(), now() "
    "WHERE now() < :lock_at "
    "ON CONFLICT (user_id, nba_game_id) WHERE status <> 'void' "
    "DO UPDATE SET picked_side = EXCLUDED.picked_side, "
    "picked_team_id = EXCLUDED.picked_team_id, "
    "model_prediction_id = EXCLUDED.model_prediction_id, "
    "model_prob = EXCLUDED.model_prob, "
    "points_if_correct = EXCLUDED.points_if_correct, updated_at = now() "
    "WHERE picks.status = 'open' AND now() < :lock_at "
    "RETURNING picks.*"
)


def write_pick(
    session: Session, *, user_id: int, game: ScheduledOutcome, side: str, team_id: int
) -> RowMapping | None:
    """Insert or change the caller's open pick on `game` while now() is
    before its lock; the written row, or None when the lock has passed or
    the pick is already settled. The caller commits.

    The model's probability for the picked side is the featured prediction
    in force now (ADR 0038), and fixes the pick's points.
    """
    lock = lock_at(game)
    prediction = _featured_prediction(session, game.nba_game_id)
    if prediction is None:
        prediction_id, model_prob = None, None
    else:
        prediction_id, home_win_prob = prediction
        model_prob = home_win_prob if side == "home" else _ONE - home_win_prob
    return (
        session.execute(
            _WRITE_PICK,
            {
                "user_id": user_id,
                "nba_game_id": game.nba_game_id,
                "season": game.season,
                "game_date": lock.astimezone(EASTERN).date(),
                "side": side,
                "team_id": team_id,
                "prediction_id": prediction_id,
                "model_prob": model_prob,
                "points": SCORING_RULE.points_if_correct(model_prob),
                "lock_at": lock,
            },
        )
        .mappings()
        .one_or_none()
    )


_DELETE_OPEN_PICK = text(
    "DELETE FROM picks WHERE user_id = :user_id AND nba_game_id = :nba_game_id "
    "AND status = 'open' AND now() < :lock_at RETURNING id"
)
_IS_LOCKED = text("SELECT now() >= :lock_at")


def withdraw_pick(session: Session, *, user_id: int, game: GameOutcome) -> bool:
    """Hard-delete the caller's open pick on `game` while now() is before
    its lock. False when nothing was deleted because the lock has passed;
    True otherwise, including when there was no open pick (the end state is
    the one asked for). The caller commits.

    The second statement only runs when nothing was deleted; a race between
    the two can only flip the answer for a no-op.
    """
    lock = lock_at(game)
    deleted = session.execute(
        _DELETE_OPEN_PICK,
        {"user_id": user_id, "nba_game_id": game.nba_game_id, "lock_at": lock},
    ).first()
    if deleted is not None:
        return True
    return not session.execute(_IS_LOCKED, {"lock_at": lock}).scalar_one()


def remove_account_predictions(session: Session, user_id: int) -> None:
    """Delete the account's ledger rows, then its picks; the caller commits.

    Ledger rows always belong to their pick's owner, so deleting by user_id
    covers every row that points at the account's picks. model_predictions
    rows are not the account's and stay.
    """
    session.execute(delete(LedgerEntry).where(LedgerEntry.user_id == user_id))
    session.execute(delete(Pick).where(Pick.user_id == user_id))

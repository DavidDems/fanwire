"""SQLAlchemy 2.0 declarative models for predictions/: the six tables.

Schema and rationale: wiki/CodeContext/Modules/0x09-predictions.md. Every
table uses a bigint identity primary key, never UUID, per
wiki/CodeContext/Modules/0x00-architecture.md "Cross-cutting conventions".

Per the same file's "Connection rule", this module imports no other module's
models: the foreign keys to teams and users are bare strings, which resolve
because tests/conftest.py and alembic/env.py import every model module.
`nba_game_id` is a plain bigint, never a foreign key: scheduled_games rows
can be deleted, and games.id exists only after the result.

`ModelVersion` is the row for a model version; the name `PredictionModel` is
kept for the forecasting Strategy interface.

model_predictions freezes at tip-off (ADR 0039 item 1): the database refuses
the change, through the function and trigger below. They are attached to the
table's `after_create`, so `Base.metadata.create_all` builds them too; the
Alembic revision that creates these tables carries a frozen copy of the SQL.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    DDL,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    event,
    false,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.db import Base

# Every refusal's message starts with 'model_prediction_locked'. No SET
# search_path: the tests' fixed clock replaces now() through the search path.
GUARD_FUNCTION_SQL = """
CREATE OR REPLACE FUNCTION model_predictions_guard() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    RAISE EXCEPTION 'model_prediction_locked: model_predictions row % is never deleted', OLD.id;
  END IF;
  IF OLD.tipoff_at > now() THEN
    RETURN NEW;
  END IF;
  IF (NEW.id, NEW.model_id, NEW.nba_game_id, NEW.season, NEW.home_team_id, NEW.away_team_id,
      NEW.tipoff_at, NEW.home_win_prob, NEW.expected_margin, NEW.expected_total,
      NEW.inputs, NEW.computed_at)
     IS DISTINCT FROM
     (OLD.id, OLD.model_id, OLD.nba_game_id, OLD.season, OLD.home_team_id, OLD.away_team_id,
      OLD.tipoff_at, OLD.home_win_prob, OLD.expected_margin, OLD.expected_total,
      OLD.inputs, OLD.computed_at) THEN
    RAISE EXCEPTION 'model_prediction_locked: row % froze at tip-off %', OLD.id, OLD.tipoff_at;
  END IF;
  IF NEW.status = OLD.status AND NEW.home_won IS NOT DISTINCT FROM OLD.home_won THEN
    RETURN NEW;
  END IF;
  IF (OLD.status = 'open'  AND NEW.status = 'final' AND NEW.home_won IS NOT NULL)
  OR (OLD.status = 'open'  AND NEW.status = 'void'  AND NEW.home_won IS NULL)
  OR (OLD.status = 'final' AND NEW.status = 'void'  AND NEW.home_won IS NOT DISTINCT FROM OLD.home_won) THEN
    RETURN NEW;
  END IF;
  RAISE EXCEPTION 'model_prediction_locked: row % cannot go from % to %', OLD.id, OLD.status, NEW.status;
END $$;
"""

GUARD_TRIGGER_SQL = """
CREATE TRIGGER trg_model_predictions_guard
BEFORE UPDATE OR DELETE ON model_predictions
FOR EACH ROW EXECUTE FUNCTION model_predictions_guard();
"""


class ModelVersion(Base):
    """One prediction model version; at most one is featured."""

    __tablename__ = "prediction_models"
    __table_args__ = (
        UniqueConstraint("key", name="uq_prediction_models_key"),
        CheckConstraint(
            "status IN ('backtest', 'live', 'retired')", name="ck_prediction_models_status"
        ),
        Index(
            "ux_prediction_models_featured",
            "featured",
            unique=True,
            postgresql_where=text("featured"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    key: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    params: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    code_ref: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    featured: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Backtest(Base):
    """One backtest run of a model version over a range of seasons."""

    __tablename__ = "prediction_backtests"
    __table_args__ = (Index("ix_prediction_backtests_model_id_ran_at", "model_id", "ran_at"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    model_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("prediction_models.id"), nullable=False
    )
    first_season: Mapped[str] = mapped_column(Text, nullable=False)
    last_season: Mapped[str] = mapped_column(Text, nullable=False)
    games: Mapped[int] = mapped_column(Integer, nullable=False)
    accuracy: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    brier: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    log_loss: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    # The 9 bins, each CalibrationBin.as_json().
    calibration: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    code_ref: Mapped[str] = mapped_column(Text, nullable=False)
    ran_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class TeamRating(Base):
    """A team's rating before and after one game, under one model version."""

    __tablename__ = "team_ratings"
    __table_args__ = (
        UniqueConstraint(
            "model_id", "team_id", "nba_game_id", name="uq_team_ratings_model_team_game"
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    model_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("prediction_models.id"), nullable=False
    )
    team_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("teams.id"), nullable=False)
    nba_game_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    game_date: Mapped[date] = mapped_column(Date, nullable=False)
    season: Mapped[str] = mapped_column(Text, nullable=False)
    rating_before: Mapped[Decimal] = mapped_column(Numeric(7, 2), nullable=False)
    rating_after: Mapped[Decimal] = mapped_column(Numeric(7, 2), nullable=False)


class ModelPrediction(Base):
    """A model version's forecast for one game; frozen at tip-off by the trigger."""

    __tablename__ = "model_predictions"
    __table_args__ = (
        CheckConstraint("home_win_prob BETWEEN 0 AND 1", name="ck_model_predictions_home_win_prob"),
        CheckConstraint("status IN ('open', 'final', 'void')", name="ck_model_predictions_status"),
        CheckConstraint(
            "(status = 'open' AND home_won IS NULL)"
            " OR (status = 'final' AND home_won IS NOT NULL)"
            " OR status = 'void'",
            name="ck_model_predictions_home_won",
        ),
        Index(
            "ux_model_predictions_model_game_live",
            "model_id",
            "nba_game_id",
            unique=True,
            postgresql_where=text("status <> 'void'"),
        ),
        Index("ix_model_predictions_nba_game_id_status", "nba_game_id", "status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    model_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("prediction_models.id"), nullable=False
    )
    nba_game_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    season: Mapped[str] = mapped_column(Text, nullable=False)
    home_team_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("teams.id"), nullable=False)
    away_team_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("teams.id"), nullable=False)
    tipoff_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    home_win_prob: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    expected_margin: Mapped[Decimal] = mapped_column(Numeric(5, 1), nullable=False)
    expected_total: Mapped[Decimal | None] = mapped_column(Numeric(5, 1), nullable=True)
    inputs: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'open'"))
    home_won: Mapped[bool | None] = mapped_column(Boolean, nullable=True)


# DDL %-formats its text, so the function's RAISE placeholders are escaped.
# SQLAlchemy leaves DDL.__init__ unannotated, hence the scoped ignores.
_GUARD_FUNCTION_DDL = DDL(GUARD_FUNCTION_SQL.replace("%", "%%"))  # type: ignore[no-untyped-call]
_GUARD_TRIGGER_DDL = DDL(GUARD_TRIGGER_SQL)  # type: ignore[no-untyped-call]
event.listen(ModelPrediction.__table__, "after_create", _GUARD_FUNCTION_DDL)
event.listen(ModelPrediction.__table__, "after_create", _GUARD_TRIGGER_DDL)


class Pick(Base):
    """A user's pick of one side of one game.

    `updated_at` has no onupdate: only a pick write sets it (with now() in its
    statement), so a settlement never counts against the hourly pick limit.
    """

    __tablename__ = "picks"
    __table_args__ = (
        CheckConstraint("picked_side IN ('home', 'away')", name="ck_picks_picked_side"),
        CheckConstraint("points_if_correct BETWEEN 10 AND 20", name="ck_picks_points_if_correct"),
        CheckConstraint("status IN ('open', 'won', 'lost', 'void')", name="ck_picks_status"),
        CheckConstraint(
            "(model_prediction_id IS NULL) = (model_prob IS NULL)", name="ck_picks_model_prob"
        ),
        Index(
            "ux_picks_user_game_live",
            "user_id",
            "nba_game_id",
            unique=True,
            postgresql_where=text("status <> 'void'"),
        ),
        Index("ix_picks_nba_game_id_status", "nba_game_id", "status"),
        Index("ix_picks_user_id_season", "user_id", "season"),
        Index("ix_picks_user_id_updated_at", "user_id", "updated_at"),
        Index(
            "ix_picks_season_game_date_settled",
            "season",
            "game_date",
            "user_id",
            postgresql_where=text("status IN ('won', 'lost')"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False)
    nba_game_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    season: Mapped[str] = mapped_column(Text, nullable=False)
    # The game's date in US Eastern time.
    game_date: Mapped[date] = mapped_column(Date, nullable=False)
    picked_side: Mapped[str] = mapped_column(Text, nullable=False)
    picked_team_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("teams.id"), nullable=False)
    model_prediction_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("model_predictions.id"), nullable=True
    )
    model_prob: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    points_if_correct: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'open'"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class LedgerEntry(Base):
    """One points movement for a pick: a positive award or a negative reversal."""

    __tablename__ = "points_ledger"
    __table_args__ = (
        CheckConstraint(
            "(kind = 'award' AND delta > 0) OR (kind = 'reversal' AND delta < 0)",
            name="ck_points_ledger_kind_sign",
        ),
        Index("ix_points_ledger_season_game_date_user_id", "season", "game_date", "user_id"),
        Index("ix_points_ledger_pick_id", "pick_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False)
    pick_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("picks.id"), nullable=False)
    delta: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    season: Mapped[str] = mapped_column(Text, nullable=False)
    game_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

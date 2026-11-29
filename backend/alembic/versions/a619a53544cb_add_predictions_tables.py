"""add the predictions tables and the model_predictions tip-off trigger

Revision ID: a619a53544cb
Revises: a3c7e1f5b9d2
Create Date: 2026-11-29 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a619a53544cb"
down_revision: str | Sequence[str] | None = "a3c7e1f5b9d2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# A frozen copy of app.predictions.models.GUARD_FUNCTION_SQL and
# GUARD_TRIGGER_SQL: a migration never imports app code.
_GUARD_FUNCTION_SQL = """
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

_GUARD_TRIGGER_SQL = """
CREATE TRIGGER trg_model_predictions_guard
BEFORE UPDATE OR DELETE ON model_predictions
FOR EACH ROW EXECUTE FUNCTION model_predictions_guard();
"""


def _id() -> sa.Column:
    return sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False)


def _now(name: str) -> sa.Column:
    return sa.Column(
        name, sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
    )


def upgrade() -> None:
    """Upgrade schema.

    PREDICTIONS-002: the six predictions tables (ADR 0037), and the trigger
    that freezes a model prediction at tip-off (ADR 0039 item 1).
    nba_game_id is a plain bigint everywhere, never a foreign key.
    """
    op.create_table(
        "prediction_models",
        _id(),
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "params",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("code_ref", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("featured", sa.Boolean(), server_default=sa.false(), nullable=False),
        _now("created_at"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key", name="uq_prediction_models_key"),
        sa.CheckConstraint(
            "status IN ('backtest', 'live', 'retired')", name="ck_prediction_models_status"
        ),
    )
    op.create_index(
        "ux_prediction_models_featured",
        "prediction_models",
        ["featured"],
        unique=True,
        postgresql_where=sa.text("featured"),
    )

    op.create_table(
        "prediction_backtests",
        _id(),
        sa.Column("model_id", sa.BigInteger(), nullable=False),
        sa.Column("first_season", sa.Text(), nullable=False),
        sa.Column("last_season", sa.Text(), nullable=False),
        sa.Column("games", sa.Integer(), nullable=False),
        sa.Column("accuracy", sa.Numeric(5, 4), nullable=False),
        sa.Column("brier", sa.Numeric(5, 4), nullable=False),
        sa.Column("log_loss", sa.Numeric(6, 4), nullable=False),
        sa.Column("calibration", postgresql.JSONB(), nullable=False),
        sa.Column("code_ref", sa.Text(), nullable=False),
        _now("ran_at"),
        sa.ForeignKeyConstraint(["model_id"], ["prediction_models.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_prediction_backtests_model_id_ran_at",
        "prediction_backtests",
        ["model_id", "ran_at"],
    )

    op.create_table(
        "team_ratings",
        _id(),
        sa.Column("model_id", sa.BigInteger(), nullable=False),
        sa.Column("team_id", sa.BigInteger(), nullable=False),
        sa.Column("nba_game_id", sa.BigInteger(), nullable=False),
        sa.Column("game_date", sa.Date(), nullable=False),
        sa.Column("season", sa.Text(), nullable=False),
        sa.Column("rating_before", sa.Numeric(7, 2), nullable=False),
        sa.Column("rating_after", sa.Numeric(7, 2), nullable=False),
        sa.ForeignKeyConstraint(["model_id"], ["prediction_models.id"]),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "model_id", "team_id", "nba_game_id", name="uq_team_ratings_model_team_game"
        ),
    )

    op.create_table(
        "model_predictions",
        _id(),
        sa.Column("model_id", sa.BigInteger(), nullable=False),
        sa.Column("nba_game_id", sa.BigInteger(), nullable=False),
        sa.Column("season", sa.Text(), nullable=False),
        sa.Column("home_team_id", sa.BigInteger(), nullable=False),
        sa.Column("away_team_id", sa.BigInteger(), nullable=False),
        sa.Column("tipoff_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("home_win_prob", sa.Numeric(5, 4), nullable=False),
        sa.Column("expected_margin", sa.Numeric(5, 1), nullable=False),
        sa.Column("expected_total", sa.Numeric(5, 1), nullable=True),
        sa.Column(
            "inputs",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        _now("computed_at"),
        sa.Column("status", sa.Text(), server_default=sa.text("'open'"), nullable=False),
        sa.Column("home_won", sa.Boolean(), nullable=True),
        sa.ForeignKeyConstraint(["model_id"], ["prediction_models.id"]),
        sa.ForeignKeyConstraint(["home_team_id"], ["teams.id"]),
        sa.ForeignKeyConstraint(["away_team_id"], ["teams.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "home_win_prob BETWEEN 0 AND 1", name="ck_model_predictions_home_win_prob"
        ),
        sa.CheckConstraint(
            "status IN ('open', 'final', 'void')", name="ck_model_predictions_status"
        ),
        sa.CheckConstraint(
            "(status = 'open' AND home_won IS NULL)"
            " OR (status = 'final' AND home_won IS NOT NULL)"
            " OR status = 'void'",
            name="ck_model_predictions_home_won",
        ),
    )
    op.create_index(
        "ux_model_predictions_model_game_live",
        "model_predictions",
        ["model_id", "nba_game_id"],
        unique=True,
        postgresql_where=sa.text("status <> 'void'"),
    )
    op.create_index(
        "ix_model_predictions_nba_game_id_status",
        "model_predictions",
        ["nba_game_id", "status"],
    )
    op.execute(_GUARD_FUNCTION_SQL)
    op.execute(_GUARD_TRIGGER_SQL)

    op.create_table(
        "picks",
        _id(),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("nba_game_id", sa.BigInteger(), nullable=False),
        sa.Column("season", sa.Text(), nullable=False),
        sa.Column("game_date", sa.Date(), nullable=False),
        sa.Column("picked_side", sa.Text(), nullable=False),
        sa.Column("picked_team_id", sa.BigInteger(), nullable=False),
        sa.Column("model_prediction_id", sa.BigInteger(), nullable=True),
        sa.Column("model_prob", sa.Numeric(5, 4), nullable=True),
        sa.Column("points_if_correct", sa.SmallInteger(), nullable=False),
        sa.Column("status", sa.Text(), server_default=sa.text("'open'"), nullable=False),
        _now("created_at"),
        _now("updated_at"),
        sa.Column("settled_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["picked_team_id"], ["teams.id"]),
        sa.ForeignKeyConstraint(["model_prediction_id"], ["model_predictions.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("picked_side IN ('home', 'away')", name="ck_picks_picked_side"),
        sa.CheckConstraint(
            "points_if_correct BETWEEN 10 AND 20", name="ck_picks_points_if_correct"
        ),
        sa.CheckConstraint("status IN ('open', 'won', 'lost', 'void')", name="ck_picks_status"),
        sa.CheckConstraint(
            "(model_prediction_id IS NULL) = (model_prob IS NULL)", name="ck_picks_model_prob"
        ),
    )
    op.create_index(
        "ux_picks_user_game_live",
        "picks",
        ["user_id", "nba_game_id"],
        unique=True,
        postgresql_where=sa.text("status <> 'void'"),
    )
    op.create_index("ix_picks_nba_game_id_status", "picks", ["nba_game_id", "status"])
    op.create_index("ix_picks_user_id_season", "picks", ["user_id", "season"])
    op.create_index("ix_picks_user_id_updated_at", "picks", ["user_id", "updated_at"])
    op.create_index(
        "ix_picks_season_game_date_settled",
        "picks",
        ["season", "game_date", "user_id"],
        postgresql_where=sa.text("status IN ('won', 'lost')"),
    )

    op.create_table(
        "points_ledger",
        _id(),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("pick_id", sa.BigInteger(), nullable=False),
        sa.Column("delta", sa.Integer(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("season", sa.Text(), nullable=False),
        sa.Column("game_date", sa.Date(), nullable=False),
        _now("created_at"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["pick_id"], ["picks.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "(kind = 'award' AND delta > 0) OR (kind = 'reversal' AND delta < 0)",
            name="ck_points_ledger_kind_sign",
        ),
    )
    op.create_index(
        "ix_points_ledger_season_game_date_user_id",
        "points_ledger",
        ["season", "game_date", "user_id"],
    )
    op.create_index("ix_points_ledger_pick_id", "points_ledger", ["pick_id"])


def downgrade() -> None:
    """Downgrade schema: the trigger, the function, then the tables in reverse order.

    Dropping a table drops its indexes and constraints with it; DROP TABLE
    fires no row trigger.
    """
    op.execute("DROP TRIGGER trg_model_predictions_guard ON model_predictions")
    op.execute("DROP FUNCTION model_predictions_guard()")
    op.drop_table("points_ledger")
    op.drop_table("picks")
    op.drop_table("model_predictions")
    op.drop_table("team_ratings")
    op.drop_table("prediction_backtests")
    op.drop_table("prediction_models")

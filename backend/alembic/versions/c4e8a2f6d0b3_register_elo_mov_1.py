"""register elo-mov-1 as the live, featured prediction model

Revision ID: c4e8a2f6d0b3
Revises: a9c2f5e8b1d4
Create Date: 2026-12-03 12:00:00.000000

PREDICTIONS-009: data only. One prediction_models row for `elo-mov-1`. The
params are a literal, never imported: a migration must not depend on app
code that may change later. tests/test_migrations_elo_mov_1.py pins them to
EloMov1().params() at head, so code and row cannot drift.

The downgrade deletes the row with its team_ratings and prediction_backtests
rows, but refuses, deleting nothing, while any model_predictions row refers
to the model: the live record is public (ADR 0039) and never deleted.
"""

import json
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c4e8a2f6d0b3"
down_revision: str | Sequence[str] | None = "a9c2f5e8b1d4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_KEY = "elo-mov-1"
_PARAMS = {
    "k": 20,
    "home_advantage": 100,
    "start_rating": 1500,
    "new_franchise_rating": 1300,
    "season_carryover": 0.75,
    "season_mean": 1505,
    "margin_divisor": 28.6,
    "neutral_game_types": ["cup-final"],
    "mov_formula": "(margin + 3) ** 0.8 / (7.5 + 0.006 * winner_diff)",
    "mov_formula_verified": False,
}


def upgrade() -> None:
    op.get_bind().execute(
        sa.text(
            "INSERT INTO prediction_models "
            "(key, name, description, params, code_ref, status, featured) "
            "VALUES (:key, :name, :description, CAST(:params AS jsonb), :code_ref, "
            "'live', true)"
        ),
        {
            "key": _KEY,
            "name": "Elo with margin of victory",
            "description": "Team ratings from past results only: no player or injury data.",
            "params": json.dumps(_PARAMS),
            "code_ref": "app.predictions.forecasting.elo.EloMov1",
        },
    )


def downgrade() -> None:
    bind = op.get_bind()
    model_id = bind.execute(
        sa.text("SELECT id FROM prediction_models WHERE key = :key"), {"key": _KEY}
    ).scalar_one_or_none()
    if model_id is None:
        return
    stored = bind.execute(
        sa.text("SELECT count(*) FROM model_predictions WHERE model_id = :m"), {"m": model_id}
    ).scalar_one()
    if stored:
        raise RuntimeError(
            f"{_KEY} has {stored} stored predictions; the live record is public "
            "(ADR 0039), so this downgrade deletes nothing"
        )
    for table in ("team_ratings", "prediction_backtests"):
        bind.execute(sa.text(f"DELETE FROM {table} WHERE model_id = :m"), {"m": model_id})
    bind.execute(sa.text("DELETE FROM prediction_models WHERE id = :m"), {"m": model_id})

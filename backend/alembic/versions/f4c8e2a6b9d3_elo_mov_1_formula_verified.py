"""mark elo-mov-1's margin-of-victory formula verified

Revision ID: f4c8e2a6b9d3
Revises: e2a6c8f4b7d1
Create Date: 2026-12-04 18:00:00.000000

PREDICTIONS-012: data only. scripts/elo_538_check.py exited 0 against 538's
nbaallelo.csv on 2026-12-04 (ADR 0040 item 8), so MOV_FORMULA_VERIFIED is
True and the stored row follows: params -> mov_formula_verified becomes true
on the 'elo-mov-1' row, every other key and column unchanged, so the row
equals EloMov1().params() at head. No parameter changes (ADR 0039). With no
such row, nothing is written. Like c4e8a2f6d0b3, it imports no app code.

The downgrade sets the flag back to false on that row only.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f4c8e2a6b9d3"
down_revision: str | Sequence[str] | None = "e2a6c8f4b7d1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_KEY = "elo-mov-1"


def _set_verified(verified: bool) -> None:
    op.get_bind().execute(
        sa.text(
            "UPDATE prediction_models "
            "SET params = jsonb_set(params, '{mov_formula_verified}', CAST(:v AS jsonb)) "
            "WHERE key = :key"
        ),
        {"v": "true" if verified else "false", "key": _KEY},
    )


def upgrade() -> None:
    _set_verified(True)


def downgrade() -> None:
    _set_verified(False)

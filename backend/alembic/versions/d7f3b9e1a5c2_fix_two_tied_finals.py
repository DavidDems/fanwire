"""correct the two stored finals that read as ties

Revision ID: d7f3b9e1a5c2
Revises: c4e8a2f6d0b3
Create Date: 2026-12-03 17:00:00.000000

Data only. No NBA game ends tied, yet two Kaggle-loaded games were stored
with the away score equal to the home score, and elo-mov-1's replay refuses a
scored tie (PREDICTIONS-007), so production's first forecast run failed on
2026-12-03. Each game's stored quarter line scores and box-score totals agree
on the real away score:

- 20400090, 2004-11-13, Toronto at Portland: stored 105-105; Toronto's
  quarters 23+22+20+37 = 102 (box total 102).
- 21000028, 2010-10-29, Memphis at Dallas: stored 90-90; Memphis's quarters
  24+17+28+22 = 91 (box total 91).

Each update applies only while the row still holds the tie, so a row already
corrected is left alone. The human approved the correction on 2026-12-03
(the loader never applies a corrected result on its own, EVENTS-008).
downgrade() writes nothing: it never restores a score known to be wrong.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d7f3b9e1a5c2"
down_revision: str | Sequence[str] | None = "c4e8a2f6d0b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# nba_game_id, the stored tied score, the corrected away score.
_CORRECTIONS = (
    (20400090, 105, 102),
    (21000028, 90, 91),
)


def upgrade() -> None:
    bind = op.get_bind()
    for nba_game_id, tied, away_score in _CORRECTIONS:
        bind.execute(
            sa.text(
                "UPDATE games SET away_score = :away "
                "WHERE nba_game_id = :g AND home_score = :tied AND away_score = :tied"
            ),
            {"g": nba_game_id, "tied": tied, "away": away_score},
        )


def downgrade() -> None:
    """Nothing: restoring a known-wrong score would break the replay again."""

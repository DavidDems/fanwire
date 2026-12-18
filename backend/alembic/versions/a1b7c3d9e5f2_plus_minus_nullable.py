"""make player_game_stats.plus_minus nullable

Revision ID: a1b7c3d9e5f2
Revises: c5e9a2d7b814
Create Date: 2026-12-18 14:00:00.000000

EVENTS-025 (ADR 0058): the NBA began recording plus-minus in 1996-97, so a
line may have none. No stored value changes. The partial index that serves
player-plus-minus-game is recreated to leave null lines out, as the model
declares it. Downgrade refuses while any null remains, then restores NOT NULL
and the played-only index.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1b7c3d9e5f2"
down_revision: str | Sequence[str] | None = "c5e9a2d7b814"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_INDEX = "ix_player_game_stats_plus_minus_played"
_PLAYED = "seconds_played IS NOT NULL"


def _recreate_index(predicate: str) -> None:
    op.drop_index(_INDEX, table_name="player_game_stats")
    op.create_index(
        _INDEX, "player_game_stats", ["plus_minus"], postgresql_where=sa.text(predicate)
    )


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column("player_game_stats", "plus_minus", existing_type=sa.Integer(), nullable=True)
    _recreate_index(f"{_PLAYED} AND plus_minus IS NOT NULL")


def downgrade() -> None:
    """Downgrade schema."""
    unrecorded = (
        op.get_bind()
        .execute(sa.text("SELECT count(*) FROM player_game_stats WHERE plus_minus IS NULL"))
        .scalar_one()
    )
    if unrecorded:
        raise RuntimeError(
            f"cannot restore NOT NULL: {unrecorded} player_game_stats rows have a null plus_minus"
        )
    op.alter_column("player_game_stats", "plus_minus", existing_type=sa.Integer(), nullable=False)
    _recreate_index(_PLAYED)

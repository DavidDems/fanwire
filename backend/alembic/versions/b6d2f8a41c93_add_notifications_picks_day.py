"""add notifications.picks_day and one picks_settled row per user per day

Revision ID: b6d2f8a41c93
Revises: f4c8e2a6b9d3
Create Date: 2026-12-17 12:00:00.000000

Brief 52 decision 8. picks_day is the game day a picks_settled row covers (null
on every older row and every other type). The unique partial index is what lets
the consumer upsert: a re-run of a corrected day cannot add a second row. Only
picks rows carry a day, so the index covers rows where picks_day IS NOT NULL
and its predicate never names the enum label: a from-scratch upgrade adds that
label (e4b7d1a9c3f6) in the same transaction, where Postgres refuses to use it.

downgrade() drops the index and the column and restores the earlier CHECK;
rows stay.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b6d2f8a41c93"
down_revision: str | Sequence[str] | None = "f4c8e2a6b9d3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_CHECK = "ck_notifications_picks_summary"
_INDEX = "uq_notifications_picks_day"
# A migration keeps its own copies so a later model change can't rewrite history.
_OLD_CHECK_SQL = (
    "num_nulls(picks_won, picks_lost, picks_voided, picks_points) IN (0, 4)"
    " AND (picks_won IS NULL OR picks_won >= 0)"
    " AND (picks_lost IS NULL OR picks_lost >= 0)"
    " AND (picks_voided IS NULL OR picks_voided >= 0)"
    " AND (void_nba_game_id IS NULL OR picks_won IS NOT NULL)"
)
_NEW_CHECK_SQL = _OLD_CHECK_SQL + " AND (picks_day IS NULL OR picks_won IS NOT NULL)"


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("notifications", sa.Column("picks_day", sa.Date(), nullable=True))
    op.drop_constraint(_CHECK, "notifications", type_="check")
    op.create_check_constraint(_CHECK, "notifications", _NEW_CHECK_SQL)
    op.create_index(
        _INDEX,
        "notifications",
        ["recipient_user_id", "picks_day"],
        unique=True,
        postgresql_where=sa.text("picks_day IS NOT NULL"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(_INDEX, table_name="notifications")
    op.drop_constraint(_CHECK, "notifications", type_="check")
    op.drop_column("notifications", "picks_day")
    op.create_check_constraint(_CHECK, "notifications", _OLD_CHECK_SQL)

"""add the picks_settled notification type and its summary columns

Revision ID: e4b7d1a9c3f6
Revises: a619a53544cb
Create Date: 2026-12-01 12:00:00.000000

NOTIFICATIONS-003 (ADR 0037). notification_type stores member NAMES
(a3f7c2e19b4d), so the new label is 'PICKS_SETTLED'. Postgres allows
ALTER TYPE ... ADD VALUE inside the upgrade's transaction but not using the
new value in it, so the CHECK below never names it.

Postgres cannot drop an enum value, so downgrade() deletes the PICKS_SETTLED
rows and rebuilds the type without it.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e4b7d1a9c3f6"
down_revision: str | Sequence[str] | None = "a619a53544cb"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_CHECK = "ck_notifications_picks_summary"
# Must match app.notifications.models.PICKS_SUMMARY_CHECK; a migration keeps
# its own copy so a later model change can't rewrite history.
_CHECK_SQL = (
    "num_nulls(picks_won, picks_lost, picks_voided, picks_points) IN (0, 4)"
    " AND (picks_won IS NULL OR picks_won >= 0)"
    " AND (picks_lost IS NULL OR picks_lost >= 0)"
    " AND (picks_voided IS NULL OR picks_voided >= 0)"
    " AND (void_nba_game_id IS NULL OR picks_won IS NOT NULL)"
)
_COLUMNS = (
    ("picks_won", sa.Integer()),
    ("picks_lost", sa.Integer()),
    ("picks_voided", sa.Integer()),
    ("picks_points", sa.Integer()),
    ("void_nba_game_id", sa.BigInteger()),
)


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("ALTER TYPE notification_type ADD VALUE IF NOT EXISTS 'PICKS_SETTLED'")
    for name, column_type in _COLUMNS:
        op.add_column("notifications", sa.Column(name, column_type, nullable=True))
    op.create_check_constraint(_CHECK, "notifications", _CHECK_SQL)


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DELETE FROM notifications WHERE type::text = 'PICKS_SETTLED'")
    op.drop_constraint(_CHECK, "notifications", type_="check")
    for name, _ in reversed(_COLUMNS):
        op.drop_column("notifications", name)
    op.execute("ALTER TYPE notification_type RENAME TO notification_type_old")
    op.execute("CREATE TYPE notification_type AS ENUM ('FOLLOW', 'REPLY', 'REPOST')")
    op.execute(
        "ALTER TABLE notifications ALTER COLUMN type TYPE notification_type "
        "USING type::text::notification_type"
    )
    op.execute("DROP TYPE notification_type_old")

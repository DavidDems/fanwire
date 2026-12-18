"""add the like notification type

Revision ID: c5e9a2d7b814
Revises: b6d2f8a41c93
Create Date: 2026-12-18 12:00:00.000000

Brief 52 deliverable 5, decision 2 (ADR 0055). notification_type stores member
NAMES (a3f7c2e19b4d), so the new label is 'LIKE'. Postgres allows
ALTER TYPE ... ADD VALUE inside the upgrade's transaction but not using the new
value in it, so nothing here names it: no CHECK and no index. A like row needs
no new constraint (the consumer serialises on the post row, ADR 0055).

Postgres cannot drop an enum value, so downgrade() deletes the LIKE rows and
rebuilds the type without it, keeping every other type (PICKS_SETTLED included).
"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c5e9a2d7b814"
down_revision: str | Sequence[str] | None = "b6d2f8a41c93"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("ALTER TYPE notification_type ADD VALUE IF NOT EXISTS 'LIKE'")


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DELETE FROM notifications WHERE type::text = 'LIKE'")
    op.execute("ALTER TYPE notification_type RENAME TO notification_type_old")
    op.execute(
        "CREATE TYPE notification_type AS ENUM ('FOLLOW', 'REPLY', 'REPOST', 'PICKS_SETTLED')"
    )
    op.execute(
        "ALTER TABLE notifications ALTER COLUMN type TYPE notification_type "
        "USING type::text::notification_type"
    )
    op.execute("DROP TYPE notification_type_old")

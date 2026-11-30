"""add users.email_verified, synced from the ID token's claim

Revision ID: a3c7e1f5b9d2
Revises: 6da4a4366b5b
Create Date: 2026-11-29 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a3c7e1f5b9d2"
down_revision: str | Sequence[str] | None = "6da4a4366b5b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema.

    USERS-012 (ADR 0046 item 6): a non-null Boolean holding the ID token's
    email_verified claim, written on an authenticated request only when it
    differs. The server default makes every existing row read false until
    its owner's next request carries the claim.
    """
    op.add_column(
        "users",
        sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    """Downgrade schema: drop the flag."""
    op.drop_column("users", "email_verified")

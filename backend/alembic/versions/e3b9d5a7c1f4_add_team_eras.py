"""add team_eras

Revision ID: e3b9d5a7c1f4
Revises: a1b7c3d9e5f2
Create Date: 2026-12-18 16:00:00.000000

EVENTS-026 (ADR 0058 item 6): a franchise's name, abbreviation, conference
and division by season. Creates the table and fills it from
app.events.franchises.FRANCHISE_ERAS for the teams already stored (the
loader keeps it equal afterwards). Downgrade drops it.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e3b9d5a7c1f4"
down_revision: str | Sequence[str] | None = "a1b7c3d9e5f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "team_eras",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("team_id", sa.BigInteger(), nullable=False),
        sa.Column("first_season", sa.Text(), nullable=False),
        sa.Column("last_season", sa.Text(), nullable=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("nickname", sa.Text(), nullable=False),
        sa.Column("abbreviation", sa.Text(), nullable=False),
        sa.Column("conference", sa.Text(), nullable=False),
        sa.Column("division", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("team_id", "first_season"),
    )
    # The data is the code's at upgrade time (the loader re-syncs it anyway).
    from app.events.franchises import FRANCHISE_ERAS

    insert = sa.text(
        "INSERT INTO team_eras (team_id, first_season, last_season, name, nickname, "
        "abbreviation, conference, division) "
        "SELECT id, :first_season, :last_season, :name, :nickname, :abbreviation, "
        ":conference, :division FROM teams WHERE nba_team_id = :nba_team_id"
    )
    bind = op.get_bind()
    for era in FRANCHISE_ERAS:
        bind.execute(
            insert,
            {
                "nba_team_id": era.nba_team_id,
                "first_season": era.first_season,
                "last_season": era.last_season,
                "name": era.name,
                "nickname": era.nickname,
                "abbreviation": era.abbreviation,
                "conference": era.conference,
                "division": era.division,
            },
        )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("team_eras")

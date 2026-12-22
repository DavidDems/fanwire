"""add the Fanwire Rating's tables

Revision ID: b4d8f2a6c0e9
Revises: e3b9d5a7c1f4
Create Date: 2026-12-20 23:00:00.000000

RATINGS-003 (ADR 0058): player_ratings, player_season_ratings and
team_season_ratings, rewritten by app.ratings.service.refresh_ratings after
each predictions batch run. Downgrade drops them.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b4d8f2a6c0e9"
down_revision: str | Sequence[str] | None = "e3b9d5a7c1f4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "player_ratings",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("player_id", sa.BigInteger(), nullable=False),
        sa.Column("rating", sa.Numeric(7, 2), nullable=False),
        sa.Column("provisional", sa.Boolean(), nullable=False),
        sa.Column("seconds_seen", sa.Integer(), nullable=False),
        sa.Column("last_nba_game_id", sa.BigInteger(), nullable=False),
        sa.Column("last_season", sa.Text(), nullable=False),
        sa.Column("peak_rating", sa.Numeric(7, 2), nullable=True),
        sa.Column("peak_season", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("player_id"),
    )
    op.create_index("ix_player_ratings_peak_rating", "player_ratings", ["peak_rating"])
    op.create_table(
        "player_season_ratings",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("player_id", sa.BigInteger(), nullable=False),
        sa.Column("season", sa.Text(), nullable=False),
        sa.Column("team_id", sa.BigInteger(), nullable=False),
        sa.Column("end_rating", sa.Numeric(7, 2), nullable=False),
        sa.Column("peak_rating", sa.Numeric(7, 2), nullable=False),
        sa.Column("seconds", sa.Integer(), nullable=False),
        sa.Column("provisional", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("player_id", "season", name="uq_player_season_ratings_player_season"),
    )
    op.create_index(
        "ix_player_season_ratings_season_end_rating",
        "player_season_ratings",
        ["season", "end_rating"],
    )
    op.create_table(
        "team_season_ratings",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("team_id", sa.BigInteger(), nullable=False),
        sa.Column("season", sa.Text(), nullable=False),
        sa.Column("rating", sa.Numeric(7, 2), nullable=False),
        sa.Column("games", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("team_id", "season", name="uq_team_season_ratings_team_season"),
    )
    op.create_index(
        "ix_team_season_ratings_season_rating", "team_season_ratings", ["season", "rating"]
    )


def downgrade() -> None:
    op.drop_table("team_season_ratings")
    op.drop_table("player_season_ratings")
    op.drop_table("player_ratings")

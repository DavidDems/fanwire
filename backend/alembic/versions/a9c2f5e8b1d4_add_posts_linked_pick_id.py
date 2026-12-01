"""add posts.linked_pick_id, a shared pick as a post's data link

Revision ID: a9c2f5e8b1d4
Revises: e4b7d1a9c3f6
Create Date: 2026-12-01 18:00:00.000000

POSTS-011 (ADR 0037, ADR 0046 item 7): a fourth data_link type, the author's
own pick, stored the ADR 0030 way -- a real nullable FK inside the two
data-link CHECKs. ON DELETE SET NULL, so withdrawing an open pick (or an
account deletion's picks delete) keeps the post and drops its link.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a9c2f5e8b1d4"
down_revision: str | Sequence[str] | None = "e4b7d1a9c3f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COLUMN = "linked_pick_id"
_FK = "fk_posts_linked_pick_id_picks"
_INDEX = "ix_posts_linked_pick_id"

# Each CHECK's text before and after this revision. The new text matches
# app.posts.models.Post; a migration keeps its own copy so a later model
# change can't rewrite history.
_OLD_CHECKS = {
    "ck_posts_one_data_link": (
        "num_nonnulls(linked_game_id, linked_player_game_stats_id, linked_player_id) <= 1"
    ),
    "ck_posts_no_data_link_on_reply": (
        "NOT is_reply OR (linked_game_id IS NULL AND linked_player_game_stats_id IS NULL "
        "AND linked_player_id IS NULL AND linked_player_scope IS NULL)"
    ),
}
_NEW_CHECKS = {
    "ck_posts_one_data_link": (
        "num_nonnulls(linked_game_id, linked_player_game_stats_id, linked_player_id, "
        "linked_pick_id) <= 1"
    ),
    "ck_posts_no_data_link_on_reply": (
        "NOT is_reply OR (linked_game_id IS NULL AND linked_player_game_stats_id IS NULL "
        "AND linked_player_id IS NULL AND linked_player_scope IS NULL "
        "AND linked_pick_id IS NULL)"
    ),
}


def _replace_checks(checks: dict[str, str]) -> None:
    """Drop and recreate each CHECK under the same name with `checks`' text."""
    for name, condition in checks.items():
        op.drop_constraint(name, "posts", type_="check")
        op.create_check_constraint(name, "posts", condition)


def upgrade() -> None:
    """Upgrade schema.

    Nullable with no default, so every existing row has it null and passes
    both widened CHECKs. The partial index serves the SET NULL that a picks
    delete runs against posts.
    """
    op.add_column("posts", sa.Column(_COLUMN, sa.BigInteger(), nullable=True))
    op.create_foreign_key(_FK, "posts", "picks", [_COLUMN], ["id"], ondelete="SET NULL")
    op.create_index(_INDEX, "posts", [_COLUMN], postgresql_where=sa.text(f"{_COLUMN} IS NOT NULL"))
    _replace_checks(_NEW_CHECKS)


def downgrade() -> None:
    """Downgrade schema: the old CHECK text first, while the column exists
    for the drop, then the index, the FK and the column."""
    _replace_checks(_OLD_CHECKS)
    op.drop_index(_INDEX, table_name="posts")
    op.drop_constraint(_FK, "posts", type_="foreignkey")
    op.drop_column("posts", _COLUMN)

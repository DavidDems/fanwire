"""grant the runtime login the ratings step's writes

Revision ID: c7e1a5b9d3f6
Revises: b4d8f2a6c0e9
Create Date: 2026-12-20 23:05:00.000000

The default privileges of the runtime grants (c339a6600d70) give a new table
SELECT and INSERT only; later migrations grant any further right explicitly
(the e2a6c8f4b7d1 pattern). `app.ratings.service.refresh_ratings` updates a
changed rating and deletes a player or season no longer in the replay, so it
needs UPDATE and DELETE on the three ratings tables. Like the grants file, it
does nothing where the login does not exist.
"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c7e1a5b9d3f6"
down_revision: str | Sequence[str] | None = "b4d8f2a6c0e9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PRIVILEGES = """
    GRANT UPDATE, DELETE ON public.player_ratings, public.player_season_ratings,
        public.team_season_ratings TO fanwire_runtime;
"""


def _if_runtime_exists(statements: str) -> str:
    return (
        "DO $grants$ BEGIN "
        "IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'fanwire_runtime') THEN "
        f"{statements} END IF; END $grants$;"
    )


def upgrade() -> None:
    op.execute(_if_runtime_exists(_PRIVILEGES))


def downgrade() -> None:
    op.execute(
        _if_runtime_exists(
            _PRIVILEGES.replace("GRANT", "REVOKE").replace(
                "TO fanwire_runtime", "FROM fanwire_runtime"
            )
        )
    )

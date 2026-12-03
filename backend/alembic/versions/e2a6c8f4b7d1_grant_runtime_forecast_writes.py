"""grant the runtime login the forecast step's writes

Revision ID: e2a6c8f4b7d1
Revises: d7f3b9e1a5c2
Create Date: 2026-12-03 19:00:00.000000

Track 50's grants (`runtime_grants_50.sql`, revision c339a6600d70) left the
predictions tables the forecast step writes read-only, and track 41 merged
that step in parallel, so production's first forecast run failed on
2026-12-03 with `permission denied for table team_ratings`. As that file
says, a later migration grants any further right explicitly. The step
(`app.predictions.live`) needs:

- team_ratings: INSERT, and DELETE when a corrected past result rewrites the
  model's rows (both recomputed from games on every run);
- prediction_backtests: INSERT, the model's one row on its first run;
- model_predictions: INSERT (UPDATE was already granted; the trigger still
  refuses any write after tip-off, ADR 0039).

Like the grants file, it does nothing where the login does not exist (local
development and tests that never provision it).
"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e2a6c8f4b7d1"
down_revision: str | Sequence[str] | None = "d7f3b9e1a5c2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PRIVILEGES = """
    GRANT INSERT, DELETE ON public.team_ratings TO fanwire_runtime;
    GRANT INSERT ON public.prediction_backtests, public.model_predictions TO fanwire_runtime;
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

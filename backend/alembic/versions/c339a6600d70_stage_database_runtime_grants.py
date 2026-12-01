"""Stage application DML for the provisioned runtime login."""

from pathlib import Path

from alembic import op

revision = "c339a6600d70"
down_revision = "a619a53544cb"
branch_labels = None
depends_on = None


def upgrade() -> None:
    grants = Path(__file__).resolve().parents[1] / "runtime_grants_50.sql"
    op.execute(grants.read_text(encoding="utf-8"))


def downgrade() -> None:
    # Roll back the callers first. Credentials and role ownership stay with
    # the owner across a code rollback; production recovery never drops data.
    op.execute("""
        DO $rollback$
        BEGIN
            IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'fanwire_runtime') THEN
                REVOKE ALL ON ALL TABLES IN SCHEMA public FROM fanwire_runtime;
                REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM fanwire_runtime;
                ALTER DEFAULT PRIVILEGES IN SCHEMA public
                    REVOKE SELECT, INSERT ON TABLES FROM fanwire_runtime;
                ALTER DEFAULT PRIVILEGES IN SCHEMA public
                    REVOKE USAGE ON SEQUENCES FROM fanwire_runtime;
            END IF;
        END
        $rollback$
    """)

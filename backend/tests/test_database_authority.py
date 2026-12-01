"""Exercise the migration-to-runtime handoff against a disposable Postgres database."""

from datetime import date

import pytest
from psycopg.errors import InsufficientPrivilege
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session

from app import migrate
from app.users.service import create_user


def test_runtime_grants_after_migration(postgres_url, monkeypatch):
    # Provisioning creates the login before grants are staged. Only production
    # code installs the grants. No fixture grants table or schema privileges.
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    owner = create_engine(postgres_url)
    runtime = create_engine(make_url(postgres_url).set(
        username="fanwire_runtime", password="fixture-password"
    ))
    with owner.begin() as conn:
        conn.exec_driver_sql("CREATE ROLE fanwire_runtime LOGIN PASSWORD 'fixture-password'")
    try:
        result = migrate.handler({}, None)
        with owner.begin() as conn:
            assert conn.scalar(text("SELECT version_num FROM alembic_version")) == result["revision"]
            # Future migrations need working defaults for tables and sequences.
            conn.exec_driver_sql(
                "CREATE TABLE public.future_scores (id bigserial PRIMARY KEY, points integer)"
            )

        with runtime.begin() as conn:
            assert conn.scalar(text("SELECT current_user")) == "fanwire_runtime"
            assert conn.scalar(text("SELECT has_table_privilege(current_user, 'users', 'INSERT')"))
            assert conn.scalar(text("INSERT INTO future_scores (points) VALUES (3) RETURNING id")) == 1

        with Session(runtime) as session:
            user = create_user(session, cognito_sub="track50-fixture", username="fixture",
                               date_of_birth=date(1990, 1, 1))
            user_id = user.id

        # The previous application's credential can still serve the committed
        # row during rollback. The grants stage never changes its ownership.
        with owner.begin() as conn:
            username = conn.scalar(
                text("UPDATE users SET description='after rollback' WHERE id=:id RETURNING username"),
                {"id": user_id},
            )
            assert username == "fixture"
        with runtime.begin() as conn:
            description = conn.scalar(text("SELECT description FROM users WHERE id=:id"), {"id": user_id})
            assert description == "after rollback"

        denials = (
            "CREATE SCHEMA runtime_probe",
            "CREATE TABLE public.runtime_probe (id integer)",
            "CREATE FUNCTION public.runtime_probe() RETURNS integer LANGUAGE SQL AS 'SELECT 1'",
            "UPDATE alembic_version SET version_num=version_num",
        )
        for statement in denials:
            with pytest.raises(ProgrammingError) as denied, runtime.begin() as conn:
                conn.exec_driver_sql(statement)
            assert isinstance(denied.value.orig, InsufficientPrivilege)
    finally:
        runtime.dispose()
        with owner.begin() as conn:
            conn.exec_driver_sql("DROP OWNED BY fanwire_runtime")
            conn.exec_driver_sql("DROP ROLE fanwire_runtime")
        owner.dispose()

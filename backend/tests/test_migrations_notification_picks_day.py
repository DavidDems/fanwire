"""Brief 52 decision 8: the Alembic revision b6d2f8a41c93 that adds
notifications.picks_day, the unique partial index on (recipient_user_id,
picks_day) for picks_settled rows, and the widened picks-summary CHECK.

The parent is read from the revision itself, never a literal. Each test starts
from an empty public schema (tests/conftest.py postgres_url).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.db import make_engine

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_REVISION = "b6d2f8a41c93"
_INDEX = "uq_notifications_picks_day"
_CHECK = "ck_notifications_picks_summary"


def _config() -> Config:
    return Config(str(_BACKEND_DIR / "alembic.ini"))


def _parent() -> str:
    revision = ScriptDirectory.from_config(_config()).get_revision(_REVISION)
    assert revision is not None, f"no revision {_REVISION}"
    assert isinstance(revision.down_revision, str), revision.down_revision
    return revision.down_revision


@pytest.fixture()
def alembic_config(postgres_url, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    engine = make_engine(postgres_url)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    engine.dispose()
    return _config()


@pytest.fixture()
def engine(postgres_url):
    engine = make_engine(postgres_url)
    yield engine
    engine.dispose()


def _seed_user(engine, name: str) -> int:
    with engine.begin() as conn:
        return conn.execute(
            text(
                "INSERT INTO users (cognito_sub, username, date_of_birth) "
                "VALUES (:sub, :name, '1990-01-01') RETURNING id"
            ),
            {"sub": f"sub-{name}", "name": name},
        ).scalar_one()


def _insert_picks(engine, user_id: int, **columns) -> None:
    values = {
        "recipient_user_id": user_id,
        "actor_user_id": user_id,
        "picks_won": 1,
        "picks_lost": 0,
        "picks_voided": 0,
        "picks_points": 10,
        **columns,
    }
    names = ", ".join(values)
    params = ", ".join(f":{key}" for key in values)
    with engine.begin() as conn:
        conn.execute(
            text(
                f"INSERT INTO notifications (type, {names}) "
                f"VALUES (CAST('PICKS_SETTLED' AS notification_type), {params})"
            ),
            values,
        )


def _column(engine) -> tuple[str, str] | None:
    with engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT data_type, is_nullable FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = 'notifications' "
                "AND column_name = 'picks_day'"
            )
        ).first()
    return None if row is None else (row[0], row[1])


def _index_definition(engine) -> str | None:
    with engine.connect() as conn:
        return conn.execute(
            text("SELECT indexdef FROM pg_indexes WHERE indexname = :name"), {"name": _INDEX}
        ).scalar_one_or_none()


def test_the_history_has_a_single_head_and_a_parent():
    assert _parent()
    assert len(ScriptDirectory.from_config(_config()).get_heads()) == 1


def test_upgrade_adds_a_nullable_date_the_unique_partial_index_and_the_check(
    alembic_config, engine
):
    command.upgrade(alembic_config, _REVISION)

    assert _column(engine) == ("date", "YES")
    definition = _index_definition(engine)
    assert definition is not None
    assert "UNIQUE" in definition.upper()
    assert "recipient_user_id, picks_day" in definition
    # Not the enum label: a from-scratch upgrade adds that label in the same
    # transaction, where Postgres refuses to use it (e4b7d1a9c3f6).
    assert "PICKS_SETTLED" not in definition.upper()
    assert "picks_day IS NOT NULL" in definition
    with engine.connect() as conn:
        check = conn.execute(
            text("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = :n"),
            {"n": _CHECK},
        ).scalar_one()
    assert "picks_day" in check


def test_an_old_row_survives_and_has_no_day(alembic_config, engine):
    command.upgrade(alembic_config, _parent())
    user_id = _seed_user(engine, "mig_day_old")
    _insert_picks(engine, user_id)

    command.upgrade(alembic_config, _REVISION)

    with engine.connect() as conn:
        assert conn.execute(text("SELECT picks_day FROM notifications")).scalar_one() is None


def test_the_index_refuses_a_second_row_for_a_day_but_not_for_null_days(alembic_config, engine):
    command.upgrade(alembic_config, _REVISION)
    user_id = _seed_user(engine, "mig_day_unique")

    _insert_picks(engine, user_id, picks_day="2027-01-15")
    _insert_picks(engine, user_id, picks_day="2027-01-16")
    _insert_picks(engine, user_id)
    _insert_picks(engine, user_id)
    with pytest.raises(IntegrityError, match=_INDEX):
        _insert_picks(engine, user_id, picks_day="2027-01-15")


def test_the_check_refuses_a_day_without_counts(alembic_config, engine):
    command.upgrade(alembic_config, _REVISION)
    user_id = _seed_user(engine, "mig_day_check")

    with pytest.raises(IntegrityError, match=_CHECK), engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO notifications (type, recipient_user_id, actor_user_id, picks_day) "
                "VALUES (CAST('FOLLOW' AS notification_type), :u, :u, '2027-01-15')"
            ),
            {"u": user_id},
        )


def test_downgrade_removes_the_column_and_index_and_keeps_the_rows(alembic_config, engine):
    command.upgrade(alembic_config, _REVISION)
    user_id = _seed_user(engine, "mig_day_down")
    _insert_picks(engine, user_id, picks_day="2027-01-15")

    command.downgrade(alembic_config, _parent())

    assert _column(engine) is None
    assert _index_definition(engine) is None
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM notifications")).scalar_one() == 1


def test_upgrade_after_downgrade_succeeds(alembic_config, engine):
    command.upgrade(alembic_config, _REVISION)
    command.downgrade(alembic_config, _parent())

    command.upgrade(alembic_config, "head")

    assert _column(engine) == ("date", "YES")
    assert _index_definition(engine) is not None

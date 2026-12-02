"""NOTIFICATIONS-003: the Alembic revision e4b7d1a9c3f6 that adds the
picks_settled notification type.

Contract: .ai/tasks/NOTIFICATIONS-003/task.json. upgrade() adds the enum label
PICKS_SETTLED (the member's NAME: the enum stores names, migration
a3f7c2e19b4d), five nullable columns and the CHECK ck_notifications_picks_summary.
downgrade() deletes the PICKS_SETTLED rows, drops the CHECK and the columns, and
rebuilds notification_type without the label.

The parent is read from the revision itself (ScriptDirectory), never a literal:
track 38/39 units add revisions in parallel, so the head the unit chains onto is
not known when this test is written. Rows that use the new label are inserted in
a later transaction than the upgrade's (.ai/tasks/NOTIFICATIONS-003/brief.md
"ADD VALUE inside Alembic's transaction").

The tests share this module's one database (tests/conftest.py postgres_url), so
each starts from an empty public schema.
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
_REVISION = "e4b7d1a9c3f6"
_CHECK = "ck_notifications_picks_summary"
_PICKS_COLUMNS = {
    "picks_won": "integer",
    "picks_lost": "integer",
    "picks_voided": "integer",
    "picks_points": "integer",
    "void_nba_game_id": "bigint",
}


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


def _enum_labels(engine) -> set[str]:
    with engine.connect() as conn:
        return set(
            conn.execute(
                text(
                    "SELECT e.enumlabel FROM pg_enum e JOIN pg_type t ON t.oid = e.enumtypid "
                    "WHERE t.typname = 'notification_type'"
                )
            ).scalars()
        )


def _notification_columns(engine) -> dict[str, tuple[str, str]]:
    with engine.connect() as conn:
        return {
            row.column_name: (row.data_type, row.is_nullable)
            for row in conn.execute(
                text(
                    "SELECT column_name, data_type, is_nullable FROM information_schema.columns "
                    "WHERE table_schema = 'public' AND table_name = 'notifications'"
                )
            )
        }


def _check_definition(engine) -> str | None:
    with engine.connect() as conn:
        return conn.execute(
            text("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = :name"),
            {"name": _CHECK},
        ).scalar_one_or_none()


def _seed_user(engine, name: str) -> int:
    with engine.begin() as conn:
        return conn.execute(
            text(
                "INSERT INTO users (cognito_sub, username, date_of_birth) "
                "VALUES (:sub, :name, '1990-01-01') RETURNING id"
            ),
            {"sub": f"sub-{name}", "name": name},
        ).scalar_one()


def _insert(engine, user_id: int, type_name: str, **columns) -> None:
    values = {"recipient_user_id": user_id, "actor_user_id": user_id, **columns}
    names = ", ".join(["type", *values])
    params = ", ".join(["CAST(:type AS notification_type)", *(f":{key}" for key in values)])
    with engine.begin() as conn:
        conn.execute(
            text(f"INSERT INTO notifications ({names}) VALUES ({params})"),
            {"type": type_name, **values},
        )


# ------------------------------------------------------------------- history


def test_the_revision_exists_with_a_single_parent():
    assert _parent()


def test_the_history_has_a_single_head():
    heads = ScriptDirectory.from_config(_config()).get_heads()

    assert len(heads) == 1, heads


# ------------------------------------------------------------ upgrade/downgrade


def test_upgrade_adds_the_label_the_columns_and_the_check(alembic_config, engine):
    command.upgrade(alembic_config, _REVISION)

    assert {"FOLLOW", "REPLY", "REPOST", "PICKS_SETTLED"} <= _enum_labels(engine)
    columns = _notification_columns(engine)
    for name, data_type in _PICKS_COLUMNS.items():
        assert columns.get(name) == (data_type, "YES"), name
    definition = _check_definition(engine)
    assert definition is not None
    # The CHECK runs in the upgrade's transaction, where the new label is unusable.
    assert "PICKS_SETTLED" not in definition.upper()


def test_void_nba_game_id_has_no_foreign_key(alembic_config, engine):
    command.upgrade(alembic_config, _REVISION)

    with engine.connect() as conn:
        foreign_keys = conn.execute(
            text(
                "SELECT a.attname FROM pg_constraint c "
                "JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = ANY(c.conkey) "
                "WHERE c.contype = 'f' AND c.conrelid = 'notifications'::regclass"
            )
        ).scalars()
        assert "void_nba_game_id" not in set(foreign_keys)


def test_a_full_row_inserts_and_a_partial_row_is_refused(alembic_config, engine):
    command.upgrade(alembic_config, _REVISION)
    user_id = _seed_user(engine, "mig_full")

    _insert(
        engine,
        user_id,
        "PICKS_SETTLED",
        picks_won=0,
        picks_lost=0,
        picks_voided=1,
        picks_points=0,
        void_nba_game_id=22_600_123,
    )
    with pytest.raises(IntegrityError, match=_CHECK):
        _insert(engine, user_id, "PICKS_SETTLED", picks_won=3)

    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM notifications")).scalar_one() == 1


def test_downgrade_removes_the_label_and_columns_and_keeps_other_rows(alembic_config, engine):
    command.upgrade(alembic_config, _REVISION)
    user_id = _seed_user(engine, "mig_down")
    for type_name, reference_id in (("FOLLOW", user_id), ("REPLY", 41), ("REPOST", 42)):
        _insert(engine, user_id, type_name, reference_id=reference_id)
    _insert(
        engine,
        user_id,
        "PICKS_SETTLED",
        picks_won=6,
        picks_lost=4,
        picks_voided=0,
        picks_points=68,
    )

    command.downgrade(alembic_config, _parent())

    assert _enum_labels(engine) == {"FOLLOW", "REPLY", "REPOST"}
    assert not set(_PICKS_COLUMNS) & set(_notification_columns(engine))
    assert _check_definition(engine) is None
    with engine.connect() as conn:
        kept = conn.execute(
            text("SELECT type::text, reference_id FROM notifications ORDER BY reference_id")
        ).all()
    assert sorted((row[0], row[1]) for row in kept) == sorted(
        [("FOLLOW", user_id), ("REPLY", 41), ("REPOST", 42)]
    )


def test_upgrade_after_downgrade_succeeds(alembic_config, engine):
    command.upgrade(alembic_config, _REVISION)
    command.downgrade(alembic_config, _parent())

    command.upgrade(alembic_config, "head")

    assert "PICKS_SETTLED" in _enum_labels(engine)
    assert set(_PICKS_COLUMNS) <= set(_notification_columns(engine))
    assert _check_definition(engine) is not None
    assert len(ScriptDirectory.from_config(_config()).get_heads()) == 1

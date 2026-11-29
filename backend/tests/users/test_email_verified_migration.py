"""USERS-012: the Alembic revision that adds users.email_verified.

Written before the revision exists. Its id is not known in advance (and
PREDICTIONS-002 may stack a revision on top of it), so the test finds it as
the one revision whose script adds an email_verified column, then checks:
the history still has a single head, an existing row reads false after the
upgrade, and the downgrade drops the column.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text

from alembic import command
from app.db import make_engine

BACKEND = Path(__file__).resolve().parents[2]


def _config() -> Config:
    return Config(str(BACKEND / "alembic.ini"))


def _email_verified_revision(script: ScriptDirectory):
    adding = [
        rev
        for rev in script.walk_revisions()
        if "email_verified" in Path(rev.path).read_text(encoding="utf8")
        and "add_column" in Path(rev.path).read_text(encoding="utf8")
    ]
    assert len(adding) == 1, f"expected one revision adding email_verified, found {adding}"
    return adding[0]


@pytest.fixture()
def migration_case(postgres_url, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    config = _config()
    engine = make_engine(postgres_url)
    command.downgrade(config, "base")
    yield config, engine
    command.downgrade(config, "base")
    engine.dispose()


def _users_columns(engine) -> dict:
    return {column["name"]: column for column in inspect(engine).get_columns("users")}


def test_the_history_still_has_a_single_head():
    heads = ScriptDirectory.from_config(_config()).get_heads()

    assert len(heads) == 1, heads


def test_the_revision_adds_a_false_default_column_and_its_downgrade_drops_it(migration_case):
    config, engine = migration_case
    revision = _email_verified_revision(ScriptDirectory.from_config(config))
    parent = revision.down_revision
    assert isinstance(parent, str), "the revision chains onto one parent"

    command.upgrade(config, parent)
    assert "email_verified" not in _users_columns(engine)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO users (cognito_sub, username, date_of_birth) "
                "VALUES ('sub-existing', 'existing_row', '1990-01-01')"
            )
        )

    command.upgrade(config, "head")
    column = _users_columns(engine)["email_verified"]
    assert column["nullable"] is False
    assert "false" in str(column["default"]).lower()
    with engine.connect() as conn:
        stored = conn.scalar(
            text("SELECT email_verified FROM users WHERE cognito_sub = 'sub-existing'")
        )
    assert stored is False

    command.downgrade(config, parent)
    assert "email_verified" not in _users_columns(engine)

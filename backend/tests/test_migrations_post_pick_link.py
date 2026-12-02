"""POSTS-011's migration: posts gains linked_pick_id (bigint, nullable), with
FK fk_posts_linked_pick_id_picks to picks.id ON DELETE SET NULL and the
partial index ix_posts_linked_pick_id (WHERE linked_pick_id IS NOT NULL),
and the two data-link CHECKs are recreated under the same names with the new
column: ck_posts_one_data_link counts it in num_nonnulls, and
ck_posts_no_data_link_on_reply adds `linked_pick_id IS NULL`. downgrade()
restores both CHECKs' old text and drops the index, the FK and the column.
Written before the revision exists.

Spec: .ai/tasks/POSTS-011/task.json. The revision id is fixed
(a9c2f5e8b1d4); its parent is whatever single head main had when the unit
started, so it is read from ScriptDirectory (the revision's down_revision),
never written here as a literal. Every test starts from an empty public
schema, since the module shares one database (tests/conftest.py
postgres_url).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text

from alembic import command
from app.db import make_engine

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_REVISION = "a9c2f5e8b1d4"

_COLUMN = "linked_pick_id"
_FK = "fk_posts_linked_pick_id_picks"
_INDEX = "ix_posts_linked_pick_id"
_ONE_LINK = "ck_posts_one_data_link"
_NO_LINK_ON_REPLY = "ck_posts_no_data_link_on_reply"
_REPLY_NULL_COLUMNS = (
    "linked_game_id",
    "linked_player_game_stats_id",
    "linked_player_id",
    "linked_player_scope",
)


def _config() -> Config:
    return Config(str(_BACKEND_DIR / "alembic.ini"))


def _scripts() -> ScriptDirectory:
    return ScriptDirectory.from_config(_config())


def _parent() -> str:
    """The revision's own down_revision: main's single head when it started."""
    parent = _scripts().get_revision(_REVISION).down_revision
    assert isinstance(parent, str), parent
    return parent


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


def _posts_columns(engine) -> dict[str, tuple[str, str, str | None]]:
    """posts' columns: name -> (data_type, is_nullable, column_default)."""
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT column_name, data_type, is_nullable, column_default "
                "FROM information_schema.columns WHERE table_name = 'posts'"
            )
        ).all()
    return {name: (data_type, nullable, default) for name, data_type, nullable, default in rows}


def _posts_foreign_keys(engine) -> dict[str, tuple[str, str, str, str]]:
    """posts' FKs: name -> (column, referenced table, referenced column,
    pg_constraint.confdeltype)."""
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT c.conname, a.attname, rt.relname, ra.attname, c.confdeltype "
                "FROM pg_constraint c "
                "JOIN pg_class t ON t.oid = c.conrelid "
                "JOIN pg_class rt ON rt.oid = c.confrelid "
                "JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1] "
                "JOIN pg_attribute ra ON ra.attrelid = c.confrelid AND ra.attnum = c.confkey[1] "
                "WHERE c.contype = 'f' AND t.relname = 'posts'"
            )
        ).all()
    return {name: (column, table, ref, str(rule)) for name, column, table, ref, rule in rows}


def _posts_checks(engine) -> dict[str, str]:
    """posts' CHECK constraints: name -> pg_get_constraintdef."""
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT conname, pg_get_constraintdef(c.oid) FROM pg_constraint c "
                "JOIN pg_class t ON t.oid = c.conrelid "
                "WHERE c.contype = 'c' AND t.relname = 'posts'"
            )
        ).all()
    return dict(rows)


def _posts_indexes(engine) -> dict[str, str]:
    """posts' indexes: name -> indexdef."""
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT indexname, indexdef FROM pg_indexes WHERE tablename = 'posts'")
        ).all()
    return dict(rows)


# ------------------------------------------------------------------- history


def test_the_history_has_one_head_and_it_includes_the_revision():
    scripts = _scripts()
    heads = scripts.get_heads()

    assert len(heads) == 1, heads
    assert _REVISION in {rev.revision for rev in scripts.walk_revisions("base", heads[0])}


def test_the_revision_has_one_parent():
    # A single down_revision, not a merge: _parent() asserts it is one id.
    assert _parent() != _REVISION


# ------------------------------------------------------------------- upgrade


def test_upgrade_adds_a_nullable_bigint_linked_pick_id(alembic_config, engine):
    command.upgrade(alembic_config, _parent())
    assert _COLUMN not in _posts_columns(engine)

    command.upgrade(alembic_config, _REVISION)

    assert _posts_columns(engine).get(_COLUMN) == ("bigint", "YES", None)


def test_upgrade_adds_the_named_fk_to_picks_on_delete_set_null(alembic_config, engine):
    command.upgrade(alembic_config, _REVISION)

    # confdeltype 'n' is ON DELETE SET NULL.
    assert _posts_foreign_keys(engine).get(_FK) == (_COLUMN, "picks", "id", "n")


def test_upgrade_adds_the_partial_index(alembic_config, engine):
    command.upgrade(alembic_config, _parent())
    assert _INDEX not in _posts_indexes(engine)

    command.upgrade(alembic_config, _REVISION)

    definition = _posts_indexes(engine).get(_INDEX)
    assert definition is not None, sorted(_posts_indexes(engine))
    assert f"({_COLUMN})" in definition
    assert "WHERE" in definition
    assert f"{_COLUMN} IS NOT NULL" in definition


def test_upgrade_recreates_the_one_data_link_check_with_the_pick_column(alembic_config, engine):
    command.upgrade(alembic_config, _REVISION)

    definition = _posts_checks(engine)[_ONE_LINK]
    assert (
        "num_nonnulls(linked_game_id, linked_player_game_stats_id, linked_player_id, "
        "linked_pick_id) <= 1"
    ) in definition, definition


def test_upgrade_recreates_the_no_link_on_reply_check_with_the_pick_column(alembic_config, engine):
    command.upgrade(alembic_config, _REVISION)

    definition = _posts_checks(engine)[_NO_LINK_ON_REPLY]
    assert "NOT is_reply" in definition, definition
    for column in (*_REPLY_NULL_COLUMNS, _COLUMN):
        assert f"({column} IS NULL)" in definition, (column, definition)


def test_upgrade_keeps_the_same_check_names(alembic_config, engine):
    command.upgrade(alembic_config, _parent())
    before = set(_posts_checks(engine))

    command.upgrade(alembic_config, _REVISION)

    assert set(_posts_checks(engine)) == before


# ----------------------------------------------------------------- downgrade


def test_downgrade_restores_both_checks_old_text_and_removes_the_column(alembic_config, engine):
    command.upgrade(alembic_config, _parent())
    checks_before = _posts_checks(engine)
    fks_before = _posts_foreign_keys(engine)
    command.upgrade(alembic_config, _REVISION)

    command.downgrade(alembic_config, _parent())

    checks_after = _posts_checks(engine)
    assert checks_after[_ONE_LINK] == checks_before[_ONE_LINK]
    assert checks_after[_NO_LINK_ON_REPLY] == checks_before[_NO_LINK_ON_REPLY]
    assert checks_after == checks_before
    assert _COLUMN not in _posts_columns(engine)
    assert _INDEX not in _posts_indexes(engine)
    assert _FK not in _posts_foreign_keys(engine)
    assert _posts_foreign_keys(engine) == fks_before


def test_upgrade_then_downgrade_then_upgrade(alembic_config, engine):
    command.upgrade(alembic_config, _REVISION)
    command.downgrade(alembic_config, _parent())

    command.upgrade(alembic_config, _REVISION)

    assert _posts_columns(engine).get(_COLUMN) == ("bigint", "YES", None)
    assert _FK in _posts_foreign_keys(engine)
    assert _INDEX in _posts_indexes(engine)
    assert _COLUMN in _posts_checks(engine)[_ONE_LINK]

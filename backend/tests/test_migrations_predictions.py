"""PREDICTIONS-002: the Alembic revision that creates the predictions schema.

One revision creates the six tables, every named constraint and index, the
function model_predictions_guard() and its trigger trg_model_predictions_guard;
its downgrade drops the trigger, the function and the tables. It chains onto
a3c7e1f5b9d2 (USERS-012), the single head when the unit started.

The revision's id is not known in advance, and later revisions will stack on
top of it, so the tests find it by its source text and downgrade to its own
parent rather than one step below head.

The tests share this module's one database (tests/conftest.py postgres_url),
so each starts from an empty public schema.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text

from alembic import command
from app.db import make_engine

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_PARENT_REVISION = "a3c7e1f5b9d2"  # USERS-012, the head when PREDICTIONS-002 started

_TABLES = (
    "prediction_models",
    "prediction_backtests",
    "team_ratings",
    "model_predictions",
    "picks",
    "points_ledger",
)

# index name -> fragments its pg_indexes.indexdef must contain.
_INDEXES = {
    "ux_prediction_models_featured": ("create unique index", "(featured)", "where featured"),
    "ix_prediction_backtests_model_id_ran_at": ("(model_id, ran_at)",),
    "ux_model_predictions_model_game_live": (
        "create unique index",
        "(model_id, nba_game_id)",
        "where (status <> 'void'",
    ),
    "ix_model_predictions_nba_game_id_status": ("(nba_game_id, status)",),
    "ux_picks_user_game_live": (
        "create unique index",
        "(user_id, nba_game_id)",
        "where (status <> 'void'",
    ),
    "ix_picks_nba_game_id_status": ("(nba_game_id, status)",),
    "ix_picks_user_id_season": ("(user_id, season)",),
    "ix_picks_user_id_updated_at": ("(user_id, updated_at)",),
    "ix_picks_season_game_date_settled": (
        "(season, game_date, user_id)",
        "where",
        "'won'",
        "'lost'",
    ),
    "ix_points_ledger_season_game_date_user_id": ("(season, game_date, user_id)",),
    "ix_points_ledger_pick_id": ("(pick_id)",),
}

# constraint name -> (table, pg_constraint.contype)
_CONSTRAINTS = {
    "uq_prediction_models_key": ("prediction_models", "u"),
    "ck_prediction_models_status": ("prediction_models", "c"),
    "uq_team_ratings_model_team_game": ("team_ratings", "u"),
    "ck_model_predictions_home_win_prob": ("model_predictions", "c"),
    "ck_model_predictions_status": ("model_predictions", "c"),
    "ck_model_predictions_home_won": ("model_predictions", "c"),
    "ck_picks_picked_side": ("picks", "c"),
    "ck_picks_points_if_correct": ("picks", "c"),
    "ck_picks_status": ("picks", "c"),
    "ck_picks_model_prob": ("picks", "c"),
    "ck_points_ledger_kind_sign": ("points_ledger", "c"),
}

# (table, column) -> referenced table
_FOREIGN_KEYS = {
    ("prediction_backtests", "model_id"): "prediction_models",
    ("team_ratings", "model_id"): "prediction_models",
    ("team_ratings", "team_id"): "teams",
    ("model_predictions", "model_id"): "prediction_models",
    ("model_predictions", "home_team_id"): "teams",
    ("model_predictions", "away_team_id"): "teams",
    ("picks", "user_id"): "users",
    ("picks", "picked_team_id"): "teams",
    ("picks", "model_prediction_id"): "model_predictions",
    ("points_ledger", "user_id"): "users",
    ("points_ledger", "pick_id"): "picks",
}

# (table, column) -> (format_type, not null)
_COLUMNS = {
    ("prediction_models", "params"): ("jsonb", True),
    ("prediction_models", "featured"): ("boolean", True),
    ("prediction_backtests", "accuracy"): ("numeric(5,4)", True),
    ("prediction_backtests", "brier"): ("numeric(5,4)", True),
    ("prediction_backtests", "log_loss"): ("numeric(6,4)", True),
    ("prediction_backtests", "games"): ("integer", True),
    ("team_ratings", "nba_game_id"): ("bigint", True),
    ("team_ratings", "game_date"): ("date", True),
    ("team_ratings", "rating_before"): ("numeric(7,2)", True),
    ("team_ratings", "rating_after"): ("numeric(7,2)", True),
    ("model_predictions", "tipoff_at"): ("timestamp with time zone", True),
    ("model_predictions", "home_win_prob"): ("numeric(5,4)", True),
    ("model_predictions", "expected_margin"): ("numeric(5,1)", True),
    ("model_predictions", "expected_total"): ("numeric(5,1)", False),
    ("model_predictions", "inputs"): ("jsonb", True),
    ("model_predictions", "status"): ("text", True),
    ("model_predictions", "home_won"): ("boolean", False),
    ("picks", "model_prediction_id"): ("bigint", False),
    ("picks", "model_prob"): ("numeric(5,4)", False),
    ("picks", "points_if_correct"): ("smallint", True),
    ("picks", "updated_at"): ("timestamp with time zone", True),
    ("picks", "settled_at"): ("timestamp with time zone", False),
    ("points_ledger", "delta"): ("integer", True),
    ("points_ledger", "kind"): ("text", True),
}


def _config() -> Config:
    return Config(str(_BACKEND_DIR / "alembic.ini"))


def _predictions_revision():
    script = ScriptDirectory.from_config(_config())
    found = [
        rev
        for rev in script.walk_revisions()
        if "model_predictions_guard" in Path(rev.path).read_text(encoding="utf8")
        and "create_table" in Path(rev.path).read_text(encoding="utf8")
    ]
    assert len(found) == 1, f"expected one revision creating the predictions schema, found {found}"
    return found[0]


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


def _tables(engine) -> set[str]:
    with engine.connect() as conn:
        return set(
            conn.execute(
                text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
            ).scalars()
        )


def _index_definitions(engine) -> dict[str, str]:
    with engine.connect() as conn:
        return {
            row.indexname: row.indexdef.lower()
            for row in conn.execute(
                text("SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = 'public'")
            )
        }


def _constraints(engine) -> dict[str, tuple[str, str]]:
    with engine.connect() as conn:
        return {
            row.conname: (row.relname, row.contype)
            for row in conn.execute(
                text(
                    "SELECT c.conname, r.relname, c.contype FROM pg_constraint c "
                    "JOIN pg_class r ON r.oid = c.conrelid "
                    "JOIN pg_namespace n ON n.oid = r.relnamespace WHERE n.nspname = 'public'"
                )
            )
        }


def _has_trigger(engine) -> bool:
    with engine.connect() as conn:
        return (
            conn.execute(
                text("SELECT 1 FROM pg_trigger WHERE tgname = 'trg_model_predictions_guard'")
            ).first()
            is not None
        )


def _has_function(engine) -> bool:
    with engine.connect() as conn:
        return (
            conn.execute(
                text("SELECT 1 FROM pg_proc WHERE proname = 'model_predictions_guard'")
            ).first()
            is not None
        )


def _assert_the_schema_is_there(engine) -> None:
    assert set(_TABLES) <= _tables(engine)

    indexes = _index_definitions(engine)
    for name, fragments in _INDEXES.items():
        assert name in indexes, name
        for fragment in fragments:
            assert fragment in indexes[name], (name, fragment, indexes[name])

    constraints = _constraints(engine)
    for name, expected in _CONSTRAINTS.items():
        assert constraints.get(name) == expected, name

    assert _has_trigger(engine)
    assert _has_function(engine)


# ------------------------------------------------------------------- history


def test_the_history_has_a_single_head():
    heads = ScriptDirectory.from_config(_config()).get_heads()

    assert len(heads) == 1, heads


def test_the_revision_chains_onto_users_012():
    assert _predictions_revision().down_revision == _PARENT_REVISION


def test_the_revision_imports_no_app_code():
    # A migration is frozen: it copies the trigger SQL rather than importing it.
    source = Path(_predictions_revision().path).read_text(encoding="utf8")
    imported = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    assert not any(name == "app" or name.startswith("app.") for name in imported), imported


def test_env_py_registers_the_predictions_models():
    source = (_BACKEND_DIR / "alembic" / "env.py").read_text(encoding="utf8")
    imported = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
            imported.update(f"{node.module}.{alias.name}" for alias in node.names)
    assert "app.predictions.models" in imported


# ------------------------------------------------------------ upgrade/downgrade


def test_upgrade_creates_every_table_index_constraint_and_the_trigger(alembic_config, engine):
    command.upgrade(alembic_config, "head")

    _assert_the_schema_is_there(engine)


def test_upgrade_creates_the_columns_identity_keys_and_foreign_keys(alembic_config, engine):
    command.upgrade(alembic_config, "head")

    with engine.connect() as conn:
        identities = {
            row.table_name: (row.data_type, row.is_identity, row.identity_generation)
            for row in conn.execute(
                text(
                    "SELECT table_name, data_type, is_identity, identity_generation "
                    "FROM information_schema.columns "
                    "WHERE table_schema = 'public' AND column_name = 'id'"
                )
            )
        }
        columns = {
            (row.relname, row.attname): (row.type, row.attnotnull)
            for row in conn.execute(
                text(
                    "SELECT r.relname, a.attname, format_type(a.atttypid, a.atttypmod) AS type, "
                    "a.attnotnull FROM pg_attribute a JOIN pg_class r ON r.oid = a.attrelid "
                    "WHERE r.relname = ANY(:tables) AND a.attnum > 0 AND NOT a.attisdropped"
                ),
                {"tables": list(_TABLES)},
            )
        }
        foreign_keys = {
            (row.relname, row.attname): row.target
            for row in conn.execute(
                text(
                    "SELECT r.relname, a.attname, t.relname AS target FROM pg_constraint c "
                    "JOIN pg_class r ON r.oid = c.conrelid "
                    "JOIN pg_class t ON t.oid = c.confrelid "
                    "JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1] "
                    "WHERE c.contype = 'f' AND r.relname = ANY(:tables)"
                ),
                {"tables": list(_TABLES)},
            )
        }

    for table in _TABLES:
        assert identities[table] == ("bigint", "YES", "ALWAYS"), table
    for key, (type_name, not_null) in _COLUMNS.items():
        assert columns[key][0].replace(" ", "") == type_name.replace(" ", ""), key
        assert columns[key][1] is not_null, key
    assert foreign_keys == _FOREIGN_KEYS


def test_downgrade_to_the_parent_removes_the_schema_and_the_function(alembic_config, engine):
    command.upgrade(alembic_config, "head")
    command.downgrade(alembic_config, _predictions_revision().down_revision)

    assert not set(_TABLES) & _tables(engine)
    indexes = _index_definitions(engine)
    assert not set(_INDEXES) & set(indexes)
    assert not set(_CONSTRAINTS) & set(_constraints(engine))
    assert not _has_trigger(engine)
    assert not _has_function(engine)
    assert {"users", "teams"} <= _tables(engine)


def test_upgrade_downgrade_upgrade_round_trips(alembic_config, engine):
    command.upgrade(alembic_config, "head")
    command.downgrade(alembic_config, _predictions_revision().down_revision)
    command.upgrade(alembic_config, "head")

    _assert_the_schema_is_there(engine)

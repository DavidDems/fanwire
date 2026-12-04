"""PREDICTIONS-012: the data migration that marks elo-mov-1's margin formula
verified.

scripts/elo_538_check.py exited 0 against 538's nbaallelo.csv on 2026-12-04
(ADR 0040 item 8), so MOV_FORMULA_VERIFIED became True. The stored row must
follow: upgrade() sets params -> mov_formula_verified to true on the
prediction_models row with key 'elo-mov-1' only, leaving every other key,
every other column and every other model's row unchanged, and does nothing
when there is no such row. downgrade() sets it back to false on that row only.
It never touches model_predictions, team_ratings or prediction_backtests, and
imports no app code.

The revision's id is not known when this test is written, so it is found by
its source text: the one revision other than c4e8a2f6d0b3 (which registers
the model) that names both 'elo-mov-1' and mov_formula_verified. Its parent
is e2a6c8f4b7d1, the single head before it. Each test starts from an empty
public schema (tests/conftest.py postgres_url).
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
from app.predictions.forecasting.elo import EloMov1

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_KEY = "elo-mov-1"
_REGISTERS = "c4e8a2f6d0b3"
_PARENT = "e2a6c8f4b7d1"
_OTHER_PARAMS = {"k": 30, "mov_formula_verified": False}


def _config() -> Config:
    return Config(str(_BACKEND_DIR / "alembic.ini"))


def _revision():
    found = []
    for rev in ScriptDirectory.from_config(_config()).walk_revisions():
        if rev.revision == _REGISTERS:
            continue
        source = Path(rev.path).read_text(encoding="utf8")
        names_key = "'elo-mov-1'" in source or '"elo-mov-1"' in source
        if names_key and "mov_formula_verified" in source:
            found.append(rev)
    assert len(found) == 1, (
        "expected exactly one Alembic revision besides c4e8a2f6d0b3 that names "
        f"'elo-mov-1' and mov_formula_verified, found {[rev.revision for rev in found]}"
    )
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


def _rows(engine) -> dict[str, dict]:
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT * FROM prediction_models ORDER BY id")).mappings().all()
    return {row["key"]: dict(row) for row in rows}


def _version(engine) -> str:
    with engine.connect() as conn:
        return conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()


def _add_other_model(engine) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO prediction_models (key, name, description, params, code_ref, "
                "status, featured) VALUES ('other-model', 'Other', 'Another model', "
                "CAST(:params AS jsonb), 'app.other', 'backtest', false)"
            ),
            {"params": '{"k": 30, "mov_formula_verified": false}'},
        )


def _at_parent(alembic_config, engine) -> dict[str, dict]:
    command.upgrade(alembic_config, _PARENT)
    _add_other_model(engine)
    return _rows(engine)


def _with_flag(row: dict, verified: bool) -> dict:
    return {**row, "params": {**row["params"], "mov_formula_verified": verified}}


# ------------------------------------------------------------------- history


def test_the_revision_follows_the_single_head_before_it():
    assert _revision().down_revision == _PARENT


def test_the_history_has_a_single_head():
    heads = ScriptDirectory.from_config(_config()).get_heads()

    assert len(heads) == 1, heads


def test_the_migration_imports_no_app_code():
    tree = ast.parse(Path(_revision().path).read_text(encoding="utf8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
    assert not [name for name in imported if name == "app" or name.startswith("app.")]


def test_the_migration_names_no_other_predictions_table():
    source = Path(_revision().path).read_text(encoding="utf8")

    for table in ("model_predictions", "team_ratings", "prediction_backtests"):
        assert table not in source


# ------------------------------------------------------------ upgrade/downgrade


def test_upgrade_sets_the_flag_true_on_elo_mov_1_only(alembic_config, engine):
    before = _at_parent(alembic_config, engine)
    assert before[_KEY]["params"]["mov_formula_verified"] is False

    command.upgrade(alembic_config, _revision().revision)

    after = _rows(engine)
    assert after[_KEY] == _with_flag(before[_KEY], True)
    assert after["other-model"] == before["other-model"]
    assert after["other-model"]["params"] == _OTHER_PARAMS


def test_the_stored_params_equal_the_code_at_head(alembic_config, engine):
    command.upgrade(alembic_config, "head")

    assert _rows(engine)[_KEY]["params"] == EloMov1().params()


def test_downgrade_sets_the_flag_false_on_elo_mov_1_only(alembic_config, engine):
    before = _at_parent(alembic_config, engine)
    command.upgrade(alembic_config, _revision().revision)

    command.downgrade(alembic_config, _PARENT)

    assert _rows(engine) == before
    assert _version(engine) == _PARENT


def test_downgrade_then_upgrade_round_trips(alembic_config, engine):
    before = _at_parent(alembic_config, engine)
    command.upgrade(alembic_config, _revision().revision)
    command.downgrade(alembic_config, _PARENT)

    command.upgrade(alembic_config, _revision().revision)

    after = _rows(engine)
    assert after[_KEY] == _with_flag(before[_KEY], True)
    assert after["other-model"] == before["other-model"]


def test_upgrade_without_the_row_does_nothing(alembic_config, engine):
    command.upgrade(alembic_config, _PARENT)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM prediction_models WHERE key = :k"), {"k": _KEY})
    _add_other_model(engine)
    before = _rows(engine)

    command.upgrade(alembic_config, _revision().revision)

    assert _rows(engine) == before
    assert _version(engine) == _revision().revision

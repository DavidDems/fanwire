"""PREDICTIONS-009: the data migration that registers `elo-mov-1`.

upgrade() inserts one prediction_models row: key `elo-mov-1`, name `Elo with
margin of victory`, description `Team ratings from past results only: no
player or injury data.`, status `live`, featured true, code_ref
`app.predictions.forecasting.elo.EloMov1`, and params written as a literal
(the migration imports no app code); at head they equal EloMov1().params().
downgrade() deletes the row and its team_ratings and prediction_backtests
rows; when any model_predictions row references the model it raises
RuntimeError starting `elo-mov-1 has <n> stored predictions` and deletes
nothing (ADR 0039: the record is public).

The revision's id is not known when this test is written, so it is found by
its source text (the one revision that inserts key 'elo-mov-1'), and the
downgrade goes to its own parent. The tests share this module's one database
(tests/conftest.py postgres_url), so each starts from an empty public schema.
"""

from __future__ import annotations

import ast
import json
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
_ROW = {
    "key": _KEY,
    "name": "Elo with margin of victory",
    "description": "Team ratings from past results only: no player or injury data.",
    "status": "live",
    "featured": True,
    "code_ref": "app.predictions.forecasting.elo.EloMov1",
}


def _config() -> Config:
    return Config(str(_BACKEND_DIR / "alembic.ini"))


def _revision():
    script = ScriptDirectory.from_config(_config())
    found = []
    for rev in script.walk_revisions():
        source = Path(rev.path).read_text(encoding="utf8")
        if ("'elo-mov-1'" in source or '"elo-mov-1"' in source) and "prediction_models" in source:
            found.append(rev)
    assert len(found) == 1, (
        "expected exactly one Alembic revision that inserts the prediction_models row "
        f"with key 'elo-mov-1', found {[rev.revision for rev in found]}"
    )
    return found[0]


def _parent() -> str:
    revision = _revision()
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


def _models(engine) -> list:
    with engine.connect() as conn:
        return list(conn.execute(text("SELECT * FROM prediction_models ORDER BY id")).all())


def _elo_id(engine) -> int:
    (row,) = [row for row in _models(engine) if row.key == _KEY]
    return row.id


def _count(engine, table: str, model_id: int) -> int:
    with engine.connect() as conn:
        return conn.execute(
            text(f"SELECT count(*) FROM {table} WHERE model_id = :m"), {"m": model_id}
        ).scalar_one()


def _version(engine) -> str:
    with engine.connect() as conn:
        return conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()


def _seed(engine, *, predictions: int) -> dict[str, int]:
    """Two teams; for elo-mov-1 two team_ratings rows, one backtest row and
    `predictions` model_predictions rows; and another model with one rating
    and one backtest row of its own. Returns the two model ids."""
    elo = _elo_id(engine)
    with engine.begin() as conn:
        teams = [
            conn.execute(
                text(
                    "INSERT INTO teams (nba_team_id, name, abbreviation, conference, division) "
                    "VALUES (:n, :name, :abbr, 'East', 'Atlantic') RETURNING id"
                ),
                {"n": nba_team_id, "name": name, "abbr": abbr},
            ).scalar_one()
            for nba_team_id, name, abbr in (
                (1610612738, "Celtics", "BOS"),
                (1610612752, "Knicks", "NYK"),
            )
        ]
        other = conn.execute(
            text(
                "INSERT INTO prediction_models (key, name, description, params, code_ref, "
                "status, featured) VALUES ('other-model', 'Other', 'Another model', "
                "CAST('{}' AS jsonb), 'app.other', 'backtest', false) RETURNING id"
            )
        ).scalar_one()
        for model_id in (elo, other):
            conn.execute(
                text(
                    "INSERT INTO team_ratings (model_id, team_id, nba_game_id, game_date, "
                    "season, rating_before, rating_after) VALUES "
                    "(:m, :t, 22500001, '2026-01-05', '2025-26', 1500, 1507.25)"
                ),
                {"m": model_id, "t": teams[0]},
            )
            conn.execute(
                text(
                    "INSERT INTO prediction_backtests (model_id, first_season, last_season, "
                    "games, accuracy, brier, log_loss, calibration, code_ref) VALUES "
                    "(:m, '2005-06', '2025-26', 25000, 0.6612, 0.2104, 0.6083, "
                    "CAST('[]' AS jsonb), 'app.predictions.forecasting.elo.EloMov1')"
                ),
                {"m": model_id},
            )
        conn.execute(
            text(
                "INSERT INTO team_ratings (model_id, team_id, nba_game_id, game_date, season, "
                "rating_before, rating_after) VALUES "
                "(:m, :t, 22500001, '2026-01-05', '2025-26', 1500, 1492.75)"
            ),
            {"m": elo, "t": teams[1]},
        )
        for n in range(predictions):
            conn.execute(
                text(
                    "INSERT INTO model_predictions (model_id, nba_game_id, season, "
                    "home_team_id, away_team_id, tipoff_at, home_win_prob, expected_margin) "
                    "VALUES (:m, :g, '2026-27', :h, :a, '2027-01-16T00:30:00Z', 0.6, 2.5)"
                ),
                {"m": elo, "g": 22600501 + n, "h": teams[0], "a": teams[1]},
            )
    return {"elo": elo, "other": other}


# ------------------------------------------------------------------- history


def test_the_revision_exists_with_a_single_parent():
    assert _parent()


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


# ------------------------------------------------------------ upgrade/downgrade


def test_upgrade_inserts_the_row(alembic_config, engine):
    command.upgrade(alembic_config, _revision().revision)

    rows = _models(engine)
    assert len(rows) == 1
    (row,) = rows
    assert {name: getattr(row, name) for name in _ROW} == _ROW
    assert row.created_at is not None
    assert row.params == json.loads(json.dumps(EloMov1().params()))


def test_the_stored_params_equal_the_code_at_head(alembic_config, engine):
    command.upgrade(alembic_config, "head")

    (row,) = [row for row in _models(engine) if row.key == _KEY]
    assert row.params == EloMov1().params()


def test_downgrade_deletes_the_row_its_ratings_and_backtests(alembic_config, engine):
    command.upgrade(alembic_config, _revision().revision)
    ids = _seed(engine, predictions=0)

    command.downgrade(alembic_config, _parent())

    assert [row.key for row in _models(engine)] == ["other-model"]
    assert _count(engine, "team_ratings", ids["elo"]) == 0
    assert _count(engine, "prediction_backtests", ids["elo"]) == 0
    assert _count(engine, "team_ratings", ids["other"]) == 1
    assert _count(engine, "prediction_backtests", ids["other"]) == 1
    assert _version(engine) == _parent()


def test_downgrade_refuses_while_predictions_reference_the_model(alembic_config, engine):
    command.upgrade(alembic_config, _revision().revision)
    ids = _seed(engine, predictions=2)

    with pytest.raises(RuntimeError) as refused:
        command.downgrade(alembic_config, _parent())

    assert str(refused.value).startswith(f"{_KEY} has 2 stored predictions")
    assert _elo_id(engine) == ids["elo"]
    assert _count(engine, "team_ratings", ids["elo"]) == 2
    assert _count(engine, "prediction_backtests", ids["elo"]) == 1
    assert _count(engine, "model_predictions", ids["elo"]) == 2
    assert _count(engine, "team_ratings", ids["other"]) == 1
    assert _version(engine) == _revision().revision


def test_upgrade_after_downgrade_restores_the_row(alembic_config, engine):
    command.upgrade(alembic_config, _revision().revision)
    command.downgrade(alembic_config, _parent())
    assert [row.key for row in _models(engine)] == []

    command.upgrade(alembic_config, "head")

    (row,) = [row for row in _models(engine) if row.key == _KEY]
    assert {name: getattr(row, name) for name in _ROW} == _ROW
    assert row.params == EloMov1().params()
    assert len(ScriptDirectory.from_config(_config()).get_heads()) == 1

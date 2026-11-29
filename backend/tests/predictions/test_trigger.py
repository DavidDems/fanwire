"""PREDICTIONS-002: model_predictions freezes at tip-off (ADR 0039 item 1).

The database refuses the change, not only the code: the function
model_predictions_guard() and its trigger trg_model_predictions_guard, BEFORE
UPDATE OR DELETE ON model_predictions FOR EACH ROW. Every refusal's message
starts with 'model_prediction_locked'.

Each case runs twice, against a schema built by Base.metadata.create_all
(models.py attaches the DDL with an after_create event) and against one built
by `alembic upgrade head` (the migration writes the same SQL out).

The database clock is fixed with tests/predictions/db_clock.py. Rows are
written with the normal engine; the statements under test run on the clock
engine, so the trigger's now() is the instant the test sets. DELETE is
refused, so each test empties the tables with TRUNCATE, which fires no row
trigger.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from alembic import command
from app.db import Base, make_engine
from app.predictions import models as _predictions_models  # noqa: F401 — registers the tables
from tests.predictions import db_clock

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_LOCKED = "model_prediction_locked"
TIPOFF = datetime(2026, 12, 1, 0, 30, tzinfo=UTC)
BEFORE = TIPOFF - timedelta(hours=1)
AFTER = TIPOFF + timedelta(hours=1)


def _reset_public(engine) -> None:
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))


@pytest.fixture(scope="module", params=["create_all", "alembic"])
def schema(request, postgres_url):
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATABASE_URL", postgres_url)
        engine = make_engine(postgres_url)
        _reset_public(engine)
        if request.param == "create_all":
            Base.metadata.create_all(engine)
        else:
            command.upgrade(Config(str(_BACKEND_DIR / "alembic.ini")), "head")
        db_clock.install(engine)
        clock = db_clock.clock_engine(postgres_url)
        try:
            yield SimpleNamespace(kind=request.param, engine=engine, clock=clock)
        finally:
            clock.dispose()
            _reset_public(engine)
            engine.dispose()


@pytest.fixture()
def seeded(schema):
    """Two teams and one model version in emptied tables."""
    with schema.engine.begin() as conn:
        conn.execute(
            text("TRUNCATE model_predictions, prediction_models, teams RESTART IDENTITY CASCADE")
        )
        home, away = (
            conn.execute(
                text(
                    "INSERT INTO teams (nba_team_id, name, abbreviation, conference, division) "
                    "VALUES (:nba, :name, :abbr, 'East', 'Atlantic') RETURNING id"
                ),
                {"nba": nba, "name": name, "abbr": abbr},
            ).scalar_one()
            for nba, name, abbr in ((1610612738, "Celtics", "BOS"), (1610612752, "Knicks", "NYK"))
        )
        model_id = conn.execute(
            text(
                "INSERT INTO prediction_models (key, name, description, code_ref, status) "
                "VALUES ('elo-v1', 'Elo', 'Elo ratings', 'abc123', 'live') RETURNING id"
            )
        ).scalar_one()
    return SimpleNamespace(**vars(schema), home=home, away=away, model_id=model_id)


def _insert_prediction(case, *, status="open", home_won=None, nba_game_id=22600001) -> int:
    with case.engine.begin() as conn:
        return conn.execute(
            text(
                "INSERT INTO model_predictions (model_id, nba_game_id, season, home_team_id, "
                "away_team_id, tipoff_at, home_win_prob, expected_margin, expected_total, "
                "inputs, status, home_won) VALUES (:model, :game, '2026-27', :home, :away, "
                ":tipoff, 0.6100, 3.5, 221.0, CAST(:inputs AS jsonb), :status, :home_won) "
                "RETURNING id"
            ),
            {
                "model": case.model_id,
                "game": nba_game_id,
                "home": case.home,
                "away": case.away,
                "tipoff": TIPOFF,
                "inputs": '{"elo_home": 1550}',
                "status": status,
                "home_won": home_won,
            },
        ).scalar_one()


def _on_clock(case, instant: datetime, sql: str, params: dict | None = None) -> None:
    db_clock.set_clock(case.engine, instant)
    with case.clock.begin() as conn:
        conn.execute(text(sql), params or {})


def _refused(case, instant: datetime, sql: str, params: dict | None = None) -> None:
    with pytest.raises(DBAPIError) as raised:
        _on_clock(case, instant, sql, params)
    message = raised.value.orig.diag.message_primary or ""
    assert message.startswith(_LOCKED), message


def _row(case, prediction_id: int):
    with case.engine.connect() as conn:
        return conn.execute(
            text("SELECT * FROM model_predictions WHERE id = :id"), {"id": prediction_id}
        ).one()


# --------------------------------------------------------------------- catalog


def test_the_trigger_is_a_before_update_or_delete_row_trigger(seeded):
    with seeded.engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT t.tgtype, t.tgenabled, p.proname FROM pg_trigger t "
                "JOIN pg_proc p ON p.oid = t.tgfoid "
                "WHERE t.tgname = 'trg_model_predictions_guard' "
                "AND t.tgrelid = 'model_predictions'::regclass"
            )
        ).one()
    # ROW (1) | BEFORE (2) | DELETE (8) | UPDATE (16); no INSERT, no TRUNCATE.
    assert row.tgtype == 27
    assert row.tgenabled != "D"
    assert row.proname == "model_predictions_guard"


def test_the_guard_function_is_plpgsql_without_a_pinned_search_path(seeded):
    with seeded.engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT l.lanname, p.proconfig FROM pg_proc p "
                "JOIN pg_language l ON l.oid = p.prolang "
                "WHERE p.proname = 'model_predictions_guard'"
            )
        ).one()
    assert row.lanname == "plpgsql"
    # A pinned search_path would hide test_clock.now() from the trigger.
    assert row.proconfig is None


def test_the_clock_engine_reads_the_fixed_clock(seeded):
    db_clock.set_clock(seeded.engine, BEFORE)
    with seeded.clock.connect() as conn:
        assert conn.execute(text("SELECT now()")).scalar_one() == BEFORE
    with seeded.engine.connect() as conn:
        assert conn.execute(text("SELECT now()")).scalar_one() != BEFORE


# ------------------------------------------------------------ before tip-off


def test_before_tipoff_an_update_of_the_forecast_passes(seeded):
    prediction_id = _insert_prediction(seeded)

    _on_clock(seeded, BEFORE, "UPDATE model_predictions SET home_win_prob = 0.7200")

    assert float(_row(seeded, prediction_id).home_win_prob) == pytest.approx(0.72)


def test_before_tipoff_the_refresh_upsert_passes(seeded):
    prediction_id = _insert_prediction(seeded)

    _on_clock(
        seeded,
        BEFORE,
        "INSERT INTO model_predictions (model_id, nba_game_id, season, home_team_id, "
        "away_team_id, tipoff_at, home_win_prob, expected_margin, inputs) VALUES "
        "(:model, 22600001, '2026-27', :home, :away, :tipoff, 0.6600, 4.5, "
        "CAST(:inputs AS jsonb)) "
        "ON CONFLICT (model_id, nba_game_id) WHERE status <> 'void' DO UPDATE SET "
        "home_win_prob = EXCLUDED.home_win_prob, expected_margin = EXCLUDED.expected_margin, "
        "inputs = EXCLUDED.inputs, computed_at = now()",
        {
            "model": seeded.model_id,
            "home": seeded.home,
            "away": seeded.away,
            "tipoff": TIPOFF,
            "inputs": '{"elo_home": 1560}',
        },
    )

    with seeded.engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM model_predictions")).scalar_one() == 1
    row = _row(seeded, prediction_id)
    assert float(row.home_win_prob) == pytest.approx(0.66)
    assert float(row.expected_margin) == pytest.approx(4.5)
    assert row.inputs == {"elo_home": 1560}
    assert row.computed_at == BEFORE


# ------------------------------------------------- at and after tip-off: frozen


@pytest.mark.parametrize("instant", [TIPOFF, AFTER], ids=["at_tipoff", "after_tipoff"])
@pytest.mark.parametrize(
    "assignment",
    [
        "home_win_prob = 0.7200",
        "expected_margin = 9.5",
        "inputs = '{\"elo_home\": 1600}'::jsonb",
        "tipoff_at = tipoff_at + interval '1 hour'",
    ],
    ids=["home_win_prob", "expected_margin", "inputs", "tipoff_at"],
)
def test_from_tipoff_a_forecast_column_is_frozen(seeded, instant, assignment):
    prediction_id = _insert_prediction(seeded)
    before = _row(seeded, prediction_id)

    _refused(seeded, instant, f"UPDATE model_predictions SET {assignment}")

    assert _row(seeded, prediction_id) == before


# --------------------------------------------------- after tip-off: transitions


@pytest.mark.parametrize(
    ("status", "home_won", "assignment"),
    [
        ("open", None, "status = 'final', home_won = true"),
        ("open", None, "status = 'void'"),
        ("final", True, "status = 'void'"),
        ("open", None, "status = 'open'"),
        ("final", False, "home_won = false"),
    ],
    ids=["open_to_final", "open_to_void", "final_to_void", "open_no_op", "final_no_op"],
)
def test_after_tipoff_an_allowed_transition_passes(seeded, status, home_won, assignment):
    prediction_id = _insert_prediction(seeded, status=status, home_won=home_won)

    _on_clock(seeded, AFTER, f"UPDATE model_predictions SET {assignment}")

    expected = {
        "status = 'final', home_won = true": ("final", True),
        "status = 'void'": ("void", home_won),
        "status = 'open'": ("open", None),
        "home_won = false": ("final", False),
    }[assignment]
    row = _row(seeded, prediction_id)
    assert (row.status, row.home_won) == expected


@pytest.mark.parametrize(
    ("status", "home_won", "assignment"),
    [
        ("final", True, "status = 'open', home_won = NULL"),
        ("void", None, "status = 'open'"),
        ("void", None, "status = 'final', home_won = true"),
        ("final", True, "home_won = false"),
        ("open", None, "status = 'final'"),
        ("open", None, "status = 'void', home_won = true"),
        ("final", True, "status = 'void', home_won = false"),
    ],
    ids=[
        "final_to_open",
        "void_to_open",
        "void_to_final",
        "final_flips_home_won",
        "open_to_final_without_result",
        "open_to_void_with_result",
        "final_to_void_flipping_home_won",
    ],
)
def test_after_tipoff_any_other_transition_is_refused(seeded, status, home_won, assignment):
    prediction_id = _insert_prediction(seeded, status=status, home_won=home_won)

    _refused(seeded, AFTER, f"UPDATE model_predictions SET {assignment}")

    row = _row(seeded, prediction_id)
    assert (row.status, row.home_won) == (status, home_won)


# ------------------------------------------------------------------- deletion


@pytest.mark.parametrize("instant", [BEFORE, AFTER], ids=["before_tipoff", "after_tipoff"])
def test_delete_is_always_refused(seeded, instant):
    prediction_id = _insert_prediction(seeded)

    _refused(seeded, instant, "DELETE FROM model_predictions WHERE id = :id", {"id": prediction_id})

    assert _row(seeded, prediction_id).id == prediction_id

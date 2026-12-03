"""PREDICTIONS-011: backend/scripts/seed_dev_predictions.py, dev forecasts.

Written before the script exists. Run the way tests/test_seed_perf.py runs
scripts/seed_perf.py: `python scripts/seed_dev_predictions.py [--unfeature]`
as a subprocess, cwd backend/, DATABASE_URL pointing at a database migrated
to head with Alembic. The script's own connections see the fixed database
clock (tests/predictions/db_clock.py) because DATABASE_URL carries the
clock's search path as a libpq `options` parameter, the way
tests/predictions/test_predictions_run.py hands it to predictions_run.py;
the script reads `SELECT now()` once and so reads the fixed instant.

The interface these tests pin:

- `ENVIRONMENT` other than exactly "development" or "perf": a message with
  "refusing to run" and the value seen, exit 1, nothing written, before any
  database connection (an unreachable DATABASE_URL still gets the refusal).
- A run prints exactly one JSON object on stdout, {"model_key",
  "inserted", "refreshed", "unchanged", "skipped_locked"}, and exits 0.
- Another featured model: exit 1, its key and "already featured" in the
  output, nothing written.
- `--unfeature`: "dev-fixture unfeatured" (or "no dev-fixture model"),
  exit 0.
- `fixture_probability(nba_game_id) -> Decimal` is a module-level pure
  function of the script: the home_win_prob, 4 places.

Synthetic ids: teams nba_team_id 9_600_000_000 + n, schedule rows
nba_game_id 9_610_000_000 + n (task.json "Reserved ids").
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from types import ModuleType, SimpleNamespace
from urllib.parse import quote

import pytest
import sqlalchemy
from alembic.config import Config
from sqlalchemy import Engine, text

from alembic import command
from app.dependencies import get_settings
from app.predictions.scoring import SCORING_RULE
from tests.predictions import db_clock, support

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_SCRIPT = _BACKEND_DIR / "scripts" / "seed_dev_predictions.py"

KEY = "dev-fixture"
NAME = "Development fixture (not a real model)"
DESCRIPTION = "Fixture forecasts for local testing only. Never deployed."
CODE_REF = "scripts/seed_dev_predictions.py"
SEASON = "2026-27"

#: The fixed clock: 2026-12-01 12:00 US Eastern (EST, UTC-5).
NOW = datetime(2026, 12, 1, 17, 0, tzinfo=UTC)
#: A later clock that brings no new game into the window.
LATER = NOW + timedelta(minutes=30)


def _team(n: int) -> int:
    return 9_600_000_000 + n


def _game(n: int) -> int:
    return 9_610_000_000 + n


# The schedule. Starts are naive US Eastern wall times, as scheduled_games
# stores them; the comment gives the instant.
G_LAST_HOUR = _game(1)  # NOW + 6 d 23 h: 2026-12-08T16:00Z, forecast
G_PAST_WINDOW = _game(2)  # NOW + 7 d 1 h: 2026-12-08T18:00Z, not forecast
G_TIPPED_OFF = _game(3)  # NOW - 1 h: 2026-12-01T16:00Z, not forecast
G_UNDECIDED = _game(4)  # null away team, not forecast
G_TBD = _game(5)  # time TBD on 2026-12-04: locks 2026-12-04T05:00Z, forecast
G_STORED = _game(6)  # already a games row, not forecast
G_UNDERDOG = _game(8)  # 2026-12-04T00:30Z, forecast, home under 0.5
G_FAVOURITE = _game(10)  # 2026-12-03T00:00Z, forecast, home over 0.5

FORECAST = {
    G_LAST_HOUR: datetime(2026, 12, 8, 16, 0, tzinfo=UTC),
    G_TBD: datetime(2026, 12, 4, 5, 0, tzinfo=UTC),
    G_UNDERDOG: datetime(2026, 12, 4, 0, 30, tzinfo=UTC),
    G_FAVOURITE: datetime(2026, 12, 3, 0, 0, tzinfo=UTC),
}

_CLOCK_OPTIONS = "?options=" + quote(
    f"-c search_path={db_clock._SEARCH_PATH} {support.TIMEOUT_OPTIONS}"
)


# ---------------------------------------------------------------- the rule


def _expected_prob(nba_game_id: int) -> Decimal:
    """task.json's formula, in exact Decimal arithmetic."""
    digest = hashlib.sha256(str(nba_game_id).encode()).digest()
    j = Decimal(int.from_bytes(digest[:8], "big") % 3801 - 1900) / Decimal(10000)
    p = min(max(Decimal("0.5600") + j, Decimal("0.2500")), Decimal("0.7500"))
    return p.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def _expected_margin(nba_game_id: int) -> Decimal:
    p = _expected_prob(nba_game_id)
    return ((p - Decimal("0.5")) * 28).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


# -------------------------------------------------------------- the database


@pytest.fixture(scope="module")
def db(postgres_url):
    """postgres_url migrated to head, then the fixed clock installed."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DATABASE_URL", postgres_url)
        mp.delenv("ENVIRONMENT", raising=False)
        mp.delenv("PERF_JWKS_PATH", raising=False)
        get_settings.cache_clear()
        command.upgrade(Config(str(_BACKEND_DIR / "alembic.ini")), "head")
    get_settings.cache_clear()
    engine = sqlalchemy.create_engine(
        postgres_url, pool_pre_ping=True, connect_args={"options": support.TIMEOUT_OPTIONS}
    )
    db_clock.install(engine)
    clock = sqlalchemy.create_engine(
        postgres_url,
        connect_args={
            "options": f"-c search_path={db_clock._SEARCH_PATH} {support.TIMEOUT_OPTIONS}"
        },
    )
    yield SimpleNamespace(engine=engine, clock=clock, url=postgres_url + _CLOCK_OPTIONS)
    clock.dispose()
    engine.dispose()


@pytest.fixture()
def world(db):
    """Empty tables, the clock at NOW, three teams and the schedule above."""
    support.reset(db.engine)
    db_clock.set_clock(db.engine, NOW)
    home = support.add_team(db.engine, _team(1), "Fixture Home", "FXH")
    away = support.add_team(db.engine, _team(2), "Fixture Away", "FXA")
    other = support.add_team(db.engine, _team(3), "Fixture Other", "FXO")

    def schedule(game: int, starts: datetime, **kwargs) -> None:
        kwargs.setdefault("home", home)
        kwargs.setdefault("away", away)
        support.add_scheduled(db.engine, game, starts, **kwargs)

    schedule(G_LAST_HOUR, datetime(2026, 12, 8, 11, 0))
    schedule(G_PAST_WINDOW, datetime(2026, 12, 8, 13, 0))
    schedule(G_TIPPED_OFF, datetime(2026, 12, 1, 11, 0))
    schedule(G_UNDECIDED, datetime(2026, 12, 3, 19, 0), away=None)
    schedule(G_TBD, datetime(2026, 12, 4), time_tbd=True)
    schedule(G_STORED, datetime(2026, 12, 2, 19, 30))
    support.add_final(db.engine, G_STORED, datetime(2026, 12, 2, 19, 30), home=home, away=away)
    schedule(G_UNDERDOG, datetime(2026, 12, 3, 19, 30))
    schedule(G_FAVOURITE, datetime(2026, 12, 2, 19, 0))
    return SimpleNamespace(
        engine=db.engine, clock=db.clock, url=db.url, home=home, away=away, other=other
    )


def _run(
    url: str, *argv: str, environment: str | None = "development"
) -> subprocess.CompletedProcess[str]:
    # A missing script also exits non-zero and writes nothing; that is not a
    # refusal, so it must not pass as one.
    assert _SCRIPT.is_file(), f"{_SCRIPT} does not exist"
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    for key in ("ENVIRONMENT", "PERF_JWKS_PATH", "POST_EVENT_BUS_NAME", "AWS_LAMBDA_FUNCTION_NAME"):
        env.pop(key, None)
    env["DATABASE_URL"] = url
    if environment is not None:
        env["ENVIRONMENT"] = environment
    return subprocess.run(
        [sys.executable, str(_SCRIPT), *argv],
        check=False,
        cwd=_BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def _seed(url: str) -> dict:
    """A successful run's JSON summary."""
    result = _run(url)
    assert result.returncode == 0, result.stdout + result.stderr
    return json.loads(result.stdout)


def _summary(inserted: int, refreshed: int, unchanged: int, skipped_locked: int) -> dict:
    return {
        "model_key": KEY,
        "inserted": inserted,
        "refreshed": refreshed,
        "unchanged": unchanged,
        "skipped_locked": skipped_locked,
    }


def _models(engine: Engine) -> list:
    with engine.connect() as conn:
        return list(
            conn.execute(
                text(
                    "SELECT id, key, name, description, params, code_ref, status, featured "
                    "FROM prediction_models ORDER BY id"
                )
            )
        )


def _model(engine: Engine, key: str = KEY):
    rows = [row for row in _models(engine) if row.key == key]
    assert len(rows) == 1, rows
    return rows[0]


def _predictions(engine: Engine) -> dict[int, object]:
    """Every model_predictions row, by nba_game_id (one per game here)."""
    with engine.connect() as conn:
        rows = list(conn.execute(text("SELECT * FROM model_predictions ORDER BY id")))
    by_game = {row.nba_game_id: row for row in rows}
    assert len(by_game) == len(rows), rows
    return by_game


def _set_schedule(engine: Engine, game: int, **columns) -> None:
    assignments = ", ".join(f"{name} = :{name}" for name in sorted(columns))
    with engine.begin() as conn:
        conn.execute(
            text(f"UPDATE scheduled_games SET {assignments} WHERE nba_game_id = :g"),
            {**columns, "g": game},
        )


def _script_module() -> ModuleType:
    assert _SCRIPT.is_file(), f"{_SCRIPT} does not exist"
    spec = importlib.util.spec_from_file_location("seed_dev_predictions_under_test", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ------------------------------------------------------------------ refusal


@pytest.mark.parametrize("argv", [(), ("--unfeature",)], ids=["seed", "unfeature"])
@pytest.mark.parametrize("environment", [None, "production", "Development"])
def test_refuses_outside_development_and_perf_and_writes_nothing(world, environment, argv):
    support.add_model(world.engine, KEY, featured=True)
    models_before = _models(world.engine)

    result = _run(world.url, *argv, environment=environment)

    output = result.stdout + result.stderr
    assert result.returncode == 1, output
    assert "refusing to run" in output
    if environment is not None:
        assert environment in output
    assert _models(world.engine) == models_before
    assert _predictions(world.engine) == {}


@pytest.mark.parametrize("argv", [(), ("--unfeature",)], ids=["seed", "unfeature"])
def test_refuses_before_opening_a_database_connection(argv):
    unreachable = "postgresql+psycopg://refused:refused@127.0.0.1:9/none?connect_timeout=2"

    result = _run(unreachable, *argv, environment="production")

    output = result.stdout + result.stderr
    assert result.returncode == 1, output
    assert "refusing to run" in output
    assert "production" in output
    assert "OperationalError" not in output


def test_runs_in_perf_too(world):
    assert _run(world.url, environment="perf").returncode == 0


# ---------------------------------------------------------------- the model


def test_a_first_run_registers_the_featured_live_dev_fixture_model(world):
    _seed(world.url)

    assert len(_models(world.engine)) == 1
    model = _model(world.engine)
    assert (model.name, model.description, model.params, model.code_ref) == (
        NAME,
        DESCRIPTION,
        {},
        CODE_REF,
    )
    assert (model.status, model.featured) == ("live", True)


def test_a_rerun_keeps_one_dev_fixture_row(world):
    _seed(world.url)
    first = _model(world.engine)
    _seed(world.url)

    assert _models(world.engine) == [first]


def test_another_featured_model_wins_and_nothing_is_written(world):
    support.add_model(world.engine, "elo-mov-1", featured=True)
    models_before = _models(world.engine)

    result = _run(world.url)

    output = result.stdout + result.stderr
    assert result.returncode == 1, output
    assert "elo-mov-1" in output
    assert "already featured" in output
    assert _models(world.engine) == models_before
    assert _predictions(world.engine) == {}


# --------------------------------------------------------------- the window


def test_a_first_run_forecasts_the_games_in_the_next_7_days(world):
    summary = _seed(world.url)

    assert summary == _summary(inserted=4, refreshed=0, unchanged=0, skipped_locked=0)
    rows = _predictions(world.engine)
    assert set(rows) == set(FORECAST)
    assert G_LAST_HOUR in rows  # now + 6 d 23 h
    for left_out in (G_PAST_WINDOW, G_TIPPED_OFF, G_UNDECIDED, G_STORED):
        assert left_out not in rows


def test_each_row_takes_its_tipoff_from_lock_at(world):
    _seed(world.url)

    rows = _predictions(world.engine)
    assert {game: row.tipoff_at for game, row in rows.items()} == FORECAST


# ---------------------------------------------------------- the probability


@pytest.mark.parametrize("nba_game_id", [_game(1), _game(10), 22600501])
def test_fixture_probability_follows_the_hash_rule(nba_game_id):
    module = _script_module()

    value = module.fixture_probability(nba_game_id)

    assert isinstance(value, Decimal)
    assert value == _expected_prob(nba_game_id)
    assert value.as_tuple().exponent == -4


def test_fixture_probability_pins_three_known_values():
    module = _script_module()

    assert module.fixture_probability(_game(1)) == Decimal("0.3989")
    assert module.fixture_probability(_game(10)) == Decimal("0.6519")
    assert module.fixture_probability(22600501) == _expected_prob(22600501)


def test_the_forecast_games_include_an_underdog_and_a_favourite_at_home():
    """So Beat the model can fill: some home teams are underdogs."""
    module = _script_module()

    assert module.fixture_probability(G_UNDERDOG) < Decimal("0.5")
    assert module.fixture_probability(G_FAVOURITE) > Decimal("0.5")


def test_each_inserted_row_carries_the_fixture_values(world):
    _seed(world.url)

    model_id = _model(world.engine).id
    for game, row in _predictions(world.engine).items():
        assert row.model_id == model_id
        assert row.status == "open"
        assert row.home_won is None
        assert row.season == SEASON
        assert (row.home_team_id, row.away_team_id) == (world.home, world.away)
        assert row.home_win_prob == _expected_prob(game)
        assert row.expected_margin == _expected_margin(game)
        assert row.expected_total is None
        assert row.inputs == {"source": "dev-fixture"}
        assert row.computed_at == NOW


# ----------------------------------------------------------------- the upsert


def test_a_second_run_with_the_same_data_writes_nothing(world):
    _seed(world.url)
    before = _predictions(world.engine)
    db_clock.set_clock(world.engine, LATER)

    summary = _seed(world.url)

    assert summary == _summary(inserted=0, refreshed=0, unchanged=4, skipped_locked=0)
    after = _predictions(world.engine)
    assert after == before
    assert {row.computed_at for row in after.values()} == {NOW}


def test_a_changed_team_or_tipoff_refreshes_the_open_row(world):
    _seed(world.url)
    before = _predictions(world.engine)
    _set_schedule(world.engine, G_FAVOURITE, home_team_id=world.other)
    _set_schedule(world.engine, G_LAST_HOUR, date=datetime(2026, 12, 7, 20, 0))
    db_clock.set_clock(world.engine, LATER)

    summary = _seed(world.url)

    assert summary == _summary(inserted=0, refreshed=2, unchanged=2, skipped_locked=0)
    after = _predictions(world.engine)
    assert after[G_FAVOURITE].id == before[G_FAVOURITE].id
    assert after[G_FAVOURITE].home_team_id == world.other
    assert after[G_FAVOURITE].computed_at == LATER
    assert after[G_LAST_HOUR].id == before[G_LAST_HOUR].id
    assert after[G_LAST_HOUR].tipoff_at == datetime(2026, 12, 8, 1, 0, tzinfo=UTC)
    assert after[G_LAST_HOUR].computed_at == LATER
    assert after[G_TBD] == before[G_TBD]
    assert after[G_UNDERDOG] == before[G_UNDERDOG]


def test_a_row_past_its_stored_tipoff_is_never_written(world):
    """The game moved later after its row's tip-off passed: the row is
    frozen (the PREDICTIONS-002 trigger), so it is skipped and counted."""
    _seed(world.url)
    before = _predictions(world.engine)
    _set_schedule(world.engine, G_UNDERDOG, date=datetime(2026, 12, 5, 19, 30))
    db_clock.set_clock(world.engine, FORECAST[G_UNDERDOG] + timedelta(hours=1))

    summary = _seed(world.url)

    # G_FAVOURITE has tipped off (out of the window); G_PAST_WINDOW came in.
    assert summary == _summary(inserted=1, refreshed=0, unchanged=2, skipped_locked=1)
    after = _predictions(world.engine)
    assert after[G_UNDERDOG] == before[G_UNDERDOG]
    assert G_PAST_WINDOW in after


# ---------------------------------------------------------------- --unfeature


def test_unfeature_retires_dev_fixture_and_writes_no_prediction(world):
    _seed(world.url)
    before = _predictions(world.engine)

    result = _run(world.url, "--unfeature")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "dev-fixture unfeatured" in result.stdout + result.stderr
    model = _model(world.engine)
    assert (model.featured, model.status) == (False, "retired")
    assert _predictions(world.engine) == before


def test_unfeature_without_a_dev_fixture_model_says_so(world):
    result = _run(world.url, "--unfeature")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "no dev-fixture model" in result.stdout + result.stderr
    assert _models(world.engine) == []
    assert _predictions(world.engine) == {}


def test_after_unfeature_another_model_can_be_featured(world):
    _seed(world.url)
    assert _run(world.url, "--unfeature").returncode == 0

    support.add_model(world.engine, "elo-mov-1", featured=True)

    assert _model(world.engine, "elo-mov-1").featured is True


def test_a_later_run_refeatures_dev_fixture_when_no_other_model_is(world):
    _seed(world.url)
    first = _model(world.engine)
    assert _run(world.url, "--unfeature").returncode == 0

    _seed(world.url)

    assert _models(world.engine) == [first]
    model = _model(world.engine)
    assert (model.status, model.featured) == ("live", True)


def test_a_later_run_leaves_another_featured_model_alone(world):
    _seed(world.url)
    assert _run(world.url, "--unfeature").returncode == 0
    support.add_model(world.engine, "elo-mov-1", featured=True)
    models_before = _models(world.engine)
    predictions_before = _predictions(world.engine)

    result = _run(world.url)

    output = result.stdout + result.stderr
    assert result.returncode == 1, output
    assert "elo-mov-1" in output
    assert "already featured" in output
    assert _models(world.engine) == models_before
    assert _predictions(world.engine) == predictions_before


# ---------------------------------------------------------------- end to end


@pytest.fixture()
def reads_world(world):
    """Overrides tests/predictions/conftest.py's reads_world, so reads_api
    serves this module's migrated database and clock."""
    return world


def test_the_games_read_shows_the_seeded_forecast(world, reads_api):
    _seed(world.url)

    response = reads_api.get(
        f"/predictions/games?season={SEASON}&date_from=2026-12-03&date_to=2026-12-03", at=NOW
    )

    assert response.status_code == 200, response.text
    games = {game["nba_game_id"]: game for game in response.json()["games"]}
    assert set(games) == {G_UNDERDOG}
    game = games[G_UNDERDOG]
    module = _script_module()
    p = module.fixture_probability(G_UNDERDOG)
    assert game["our_prediction"]["model_key"] == KEY
    assert game["our_prediction"]["home_win_prob"] == float(p)
    assert game["points_if_correct"] == {
        "home": SCORING_RULE.points_if_correct(p),
        "away": SCORING_RULE.points_if_correct(Decimal(1) - p),
    }
    assert game["points_if_correct"] != {"home": 10, "away": 10}


# ----------------------------------------------------------------- boundaries


def _touched_modules(source: str) -> set[str]:
    """Each module the script imports; `from <package> import name` counts as
    <package>.name for the app packages."""
    packages = {"app", "app.events", "app.predictions"}
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module in packages:
                found.update(f"{module}.{alias.name}" for alias in node.names)
            else:
                found.add(module)
    return found


def test_the_script_imports_only_the_events_and_predictions_interfaces():
    assert _SCRIPT.is_file(), f"{_SCRIPT} does not exist"
    touched = _touched_modules(_SCRIPT.read_text(encoding="utf-8"))

    events = {m for m in touched if m == "app.events" or m.startswith("app.events.")}
    predictions = {m for m in touched if m == "app.predictions" or m.startswith("app.predictions.")}
    assert events == {"app.events.service"}
    assert predictions <= {"app.predictions.models", "app.predictions.service"}
    assert "app.predictions.service" in predictions

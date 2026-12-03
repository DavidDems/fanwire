"""PREDICTIONS-009: app.predictions.live.refresh_forecasts, the live run.

`refresh_forecasts(session, *, now) -> list[ForecastRunReport]` runs every
`prediction_models` row with status `live` through
`app.predictions.forecasting.registry.MODELS` (a live key missing from it
raises LookupError naming the key). For each it replays every final game
(`app.events.service.final_games(session, REPLAY_FROM_SEASON)`), keeps
`team_ratings` in step with the replay (append new rows; rewrite the model's
rows when the past changed), stores the model's one `prediction_backtests`
row on its first run with scored games, and upserts an `open`
`model_predictions` row for each game in now < tipoff_at <= now + 7 days
(`app.events.service.upcoming_games`), never writing a row whose stored
tip-off has passed. It does not commit: each test commits the session, the
way the batch and the CLI do.

The session runs on the fixed-clock engine (tests/predictions/db_clock.py)
with the database clock at the run's `now`, so the trigger and the run agree;
past tip-offs sit at least 1 hour before both. Fixtures are written with the
normal engine. The elo-mov-1 row is written through the tables
(live_support.add_elo), not the migration.

The scored seasons are 2005-06..2025-26 (app.predictions.backtest), so the
default history has 2025-26 games (a backtest row is stored) and the
skipped-backtest world has burn-in games only.
"""

from __future__ import annotations

import ast
import importlib
import logging
import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError

from app.db import make_session_factory
from app.events.service import final_games, upcoming_games
from app.predictions import live
from app.predictions.backtest import REPLAY_FROM_SEASON, run_backtest
from app.predictions.forecasting.elo import EloMov1
from app.predictions.forecasting.registry import MODELS
from app.predictions.service import lock_at
from tests.predictions import db_clock, support
from tests.predictions.live_support import (
    ELO_CODE_REF,
    ELO_KEY,
    add_elo,
    add_stored_prediction,
    assert_ratings_match_replay,
    backtest_rows,
    count,
    eastern,
    json_safe,
    prediction_rows,
    predictions_by_game,
    quantize,
    report_fields,
    stored_ratings,
)

# 12:00 US Eastern (EST) on 2027-01-10.
NOW = datetime(2027, 1, 10, 17, 0, tzinfo=UTC)
LATER = NOW + timedelta(minutes=5)
SEASON = "2026-27"
WINDOW = timedelta(days=7)

H1, H2, H3, H4, H5, H6 = range(22500001, 22500007)
H7 = 22600099
# (nba_game_id, naive US Eastern start, home, away, home score, away score, season)
HISTORY = (
    (H1, datetime(2026, 1, 5, 19, 30), "A", "B", 110, 100, "2025-26"),
    (H2, datetime(2026, 1, 7, 19, 30), "C", "D", 105, 99, "2025-26"),
    (H3, datetime(2026, 2, 1, 19, 30), "A", "C", 98, 104, "2025-26"),
    (H4, datetime(2026, 2, 3, 19, 30), "B", "D", 120, 90, "2025-26"),
    (H5, datetime(2026, 12, 1, 19, 30), "A", "D", 101, 99, SEASON),
    (H6, datetime(2026, 12, 3, 19, 30), "B", "C", 99, 112, SEASON),
)
# Burn-in seasons only: replayed, never scored.
BURN_IN = (
    (22300001, datetime(2005, 1, 10, 19, 30), "A", "B", 101, 95, "2004-05"),
    (22300002, datetime(2005, 1, 12, 19, 30), "C", "D", 99, 104, "2004-05"),
    (22300003, datetime(2005, 2, 1, 19, 30), "A", "C", 110, 108, "2004-05"),
)

U1, U2 = 22600601, 22600602
# (nba_game_id, tip-off instant, home, away)
UPCOMING = (
    (U1, NOW + timedelta(days=2), "A", "B"),
    (U2, NOW + timedelta(days=3), "C", "D"),
)


@pytest.fixture(autouse=True)
def enable_loggers(monkeypatch):
    # Alembic env.py's fileConfig disables existing loggers if a migration runs earlier.
    monkeypatch.setattr(logging.getLogger("app.predictions.live"), "disabled", False)


@pytest.fixture(scope="module")
def db(postgres_url):
    database = support.create_timed_schema(postgres_url)
    yield database
    support.drop_schema(database)


def _build(db, *, model: bool = True, history=HISTORY, upcoming=UPCOMING) -> SimpleNamespace:
    """Empty tables, the clock at NOW, teams A-D, the history's finals, the
    upcoming games' schedule rows and (with `model`) the live elo-mov-1 row."""
    engine = db.engine
    support.reset(engine)
    db_clock.set_clock(engine, NOW)
    a, b = support.add_teams(engine)
    teams = {
        "A": a,
        "B": b,
        "C": support.add_team(engine, 1610612747, "Lakers", "LAL"),
        "D": support.add_team(engine, 1610612744, "Warriors", "GSW"),
    }
    for game, starts, home, away, home_score, away_score, season in history:
        support.add_result(
            engine,
            game,
            starts,
            home=teams[home],
            away=teams[away],
            home_score=home_score,
            away_score=away_score,
            season=season,
        )
    for game, tipoff, home, away in upcoming:
        support.add_scheduled(
            engine, game, eastern(tipoff), home=teams[home], away=teams[away], season=SEASON
        )
    return SimpleNamespace(
        engine=engine,
        clock=db.clock,
        factory=make_session_factory(db.clock),
        teams=teams,
        model_id=add_elo(engine) if model else None,
    )


@pytest.fixture()
def world(db):
    return _build(db)


def _run(world, now: datetime = NOW) -> list:
    db_clock.set_clock(world.engine, now)
    with world.factory() as session:
        reports = live.refresh_forecasts(session, now=now)
        session.commit()
    return reports


def _report(world, now: datetime = NOW):
    reports = _run(world, now)
    assert [report.model_key for report in reports] == [ELO_KEY]
    return reports[0]


def _schedule(world, game: int, tipoff: datetime, home: str = "A", away: str | None = "B") -> None:
    support.add_scheduled(
        world.engine,
        game,
        eastern(tipoff),
        home=world.teams[home],
        away=None if away is None else world.teams[away],
        season=SEASON,
    )


def _add_h7(world) -> None:
    """A new final for team A (home, vs C) one day before NOW, after every
    other stored game."""
    support.add_result(
        world.engine,
        H7,
        eastern(NOW - timedelta(days=1)),
        home=world.teams["A"],
        away=world.teams["C"],
        home_score=121,
        away_score=99,
        season=SEASON,
    )


def _logged(caplog, needle: str) -> bool:
    return any(needle in message for message in caplog.messages)


# ------------------------------------------------------------- models and report


def test_a_live_key_missing_from_the_registry_raises_lookup_error_naming_it(db):
    world = _build(db, model=False)
    add_elo(world.engine, key="elo-v9", featured=False)
    assert "elo-v9" not in MODELS

    with world.factory() as session, pytest.raises(LookupError, match="elo-v9"):
        live.refresh_forecasts(session, now=NOW)


@pytest.mark.parametrize("status", ["backtest", "retired"])
def test_only_live_models_run(db, status):
    world = _build(db, model=False)
    add_elo(world.engine, status=status)

    assert _run(world) == []
    assert count(world.engine, "team_ratings") == 0
    assert count(world.engine, "model_predictions") == 0
    assert count(world.engine, "prediction_backtests") == 0


def test_a_non_live_model_missing_from_the_registry_is_left_alone(world):
    other = add_elo(world.engine, key="dev-fixture", status="retired", featured=False)

    _report(world)

    for table in ("team_ratings", "model_predictions", "prediction_backtests"):
        with world.engine.connect() as conn:
            rows = conn.execute(
                text(f"SELECT count(*) FROM {table} WHERE model_id = :m"), {"m": other}
            ).scalar_one()
        assert rows == 0, table


def test_the_first_run_reports_every_field(world):
    report = _report(world)

    assert report_fields(report) == {
        "model_key": ELO_KEY,
        "games_replayed": len(HISTORY),
        "ratings_written": 2 * len(HISTORY),
        "ratings_rewritten": False,
        "backtest_stored": True,
        "inserted": len(UPCOMING),
        "refreshed": 0,
        "unchanged": 0,
        "skipped_locked": 0,
    }
    assert type(report) is live.ForecastRunReport


# ------------------------------------------------------------------ team_ratings


def test_one_team_ratings_row_per_team_per_replayed_game(world):
    _report(world)

    stored = assert_ratings_match_replay(world.engine, world.model_id)
    assert len(stored) == 2 * len(HISTORY)
    # game_date is the game's US Eastern date.
    assert stored[(H1, world.teams["A"])].game_date == date(2026, 1, 5)
    assert stored[(H6, world.teams["C"])].season == SEASON


def test_a_new_final_game_inserts_only_its_rows(world):
    _report(world)
    before = stored_ratings(world.engine, world.model_id)
    _add_h7(world)

    report = _report(world)

    assert report.ratings_written == 2
    assert report.ratings_rewritten is False
    assert report.games_replayed == len(HISTORY) + 1
    after = assert_ratings_match_replay(world.engine, world.model_id)
    assert set(after) - set(before) == {(H7, world.teams["A"]), (H7, world.teams["C"])}
    for key, row in before.items():
        # The same row, never rewritten: same id and row version.
        assert after[key] == row, key


def test_a_corrected_past_result_rewrites_the_ratings(world, caplog):
    caplog.set_level(logging.DEBUG)
    a, d = world.teams["A"], world.teams["D"]
    final_id = add_stored_prediction(
        world.engine,
        model_id=world.model_id,
        nba_game_id=H5,
        home=a,
        away=d,
        tipoff_at=datetime(2026, 12, 2, 0, 30, tzinfo=UTC),
        status="final",
        home_won=True,
    )
    _report(world)
    before = stored_ratings(world.engine, world.model_id)
    final_before = prediction_rows(world.engine)[final_id]
    # H3 was a 98-104 away win; the resolved conflict makes it a home win.
    support.change_result(world.engine, H3, home_score=120, away_score=90)

    report = _report(world)

    assert report.ratings_rewritten is True
    assert report.ratings_written == 2 * len(HISTORY)
    assert _logged(caplog, str(H3))
    after = assert_ratings_match_replay(world.engine, world.model_id)
    for team in ("A", "C"):
        key = (H3, world.teams[team])
        assert after[key].rating_after != before[key].rating_after, key
    for game in (H1, H2):  # before the corrected game: same values
        for key in [k for k in before if k[0] == game]:
            assert after[key].rating_before == before[key].rating_before
            assert after[key].rating_after == before[key].rating_after
    assert prediction_rows(world.engine)[final_id] == final_before


def test_a_game_no_longer_replayed_rewrites_the_ratings(world, caplog):
    caplog.set_level(logging.DEBUG)
    _report(world)
    support.delete_game_rows(world.engine, H2, schedule=False)

    report = _report(world)

    assert report.ratings_rewritten is True
    assert report.ratings_written == 2 * (len(HISTORY) - 1)
    assert _logged(caplog, str(H2))
    after = assert_ratings_match_replay(world.engine, world.model_id)
    assert not [key for key in after if key[0] == H2]


# ---------------------------------------------------------------- backtest row


def test_the_first_run_stores_the_backtest_row(world):
    with world.factory() as session:
        expected = run_backtest(EloMov1(), final_games(session, REPLAY_FROM_SEASON)).overall

    report = _report(world)

    assert report.backtest_stored is True
    (row,) = backtest_rows(world.engine, world.model_id)
    assert row.first_season == "2005-06"
    assert row.last_season == "2025-26"
    assert row.games == expected.games == 4
    assert abs(row.accuracy - Decimal(repr(expected.accuracy))) <= Decimal("0.00005")
    assert abs(row.brier - Decimal(repr(expected.brier))) <= Decimal("0.00005")
    assert abs(row.log_loss - Decimal(repr(expected.log_loss))) <= Decimal("0.00005")
    assert row.calibration == [bin_.as_json() for bin_ in expected.calibration]
    assert len(row.calibration) == 9
    assert row.code_ref == f"{EloMov1.__module__}.{EloMov1.__qualname__}" == ELO_CODE_REF
    assert row.ran_at == NOW


def test_the_backtest_is_skipped_with_no_scored_games_then_stored_later(db, caplog):
    caplog.set_level(logging.DEBUG)
    world = _build(db, history=BURN_IN, upcoming=())

    first = _report(world)

    assert first.backtest_stored is False
    assert backtest_rows(world.engine, world.model_id) == []
    assert any("backtest" in message.lower() for message in caplog.messages)

    support.add_result(
        world.engine,
        22400001,
        datetime(2005, 11, 2, 19, 30),
        home=world.teams["B"],
        away=world.teams["D"],
        home_score=97,
        away_score=93,
        season="2005-06",
    )
    second = _report(world, LATER)

    assert second.backtest_stored is True
    (row,) = backtest_rows(world.engine, world.model_id)
    assert row.games == 1
    assert row.ran_at == LATER

    third = _report(world, LATER + timedelta(minutes=5))

    assert third.backtest_stored is False
    assert len(backtest_rows(world.engine, world.model_id)) == 1


# ---------------------------------------------------------------------- window


def test_the_window_is_after_now_through_seven_days(world):
    inside, edge, beyond, passed, at_now = range(22600701, 22600706)
    _schedule(world, inside, NOW + timedelta(days=6, hours=23))
    _schedule(world, edge, NOW + WINDOW)
    _schedule(world, beyond, NOW + timedelta(days=7, hours=1))
    _schedule(world, passed, NOW - timedelta(hours=2))
    _schedule(world, at_now, NOW)

    report = _report(world)

    rows = predictions_by_game(world.engine, world.model_id)
    assert set(rows) == {U1, U2, inside, edge}
    assert report.inserted == 4
    assert rows[inside].tipoff_at == NOW + timedelta(days=6, hours=23)
    assert rows[edge].tipoff_at == NOW + WINDOW


def test_a_time_tbd_game_tips_off_at_midnight_eastern(world):
    tbd = 22600710
    support.add_scheduled(
        world.engine,
        tbd,
        datetime(2027, 1, 15, 0, 0),
        home=world.teams["C"],
        away=world.teams["A"],
        season=SEASON,
        time_tbd=True,
    )

    _report(world)

    row = predictions_by_game(world.engine, world.model_id)[tbd]
    assert row.tipoff_at == datetime(2027, 1, 15, 5, 0, tzinfo=UTC)


def test_a_game_with_an_undecided_team_gets_no_prediction(world):
    no_away, no_home = 22600720, 22600721
    _schedule(world, no_away, NOW + timedelta(days=1), home="A", away=None)
    support.add_scheduled(
        world.engine,
        no_home,
        eastern(NOW + timedelta(days=1, hours=3)),
        home=None,
        away=world.teams["B"],
        season=SEASON,
    )

    report = _report(world)

    rows = predictions_by_game(world.engine, world.model_id)
    assert no_away not in rows
    assert no_home not in rows
    assert set(rows) == {U1, U2}
    assert report.inserted == 2


# ---------------------------------------------------------------------- upsert


def test_an_inserted_prediction_holds_the_models_forecast(world):
    with world.factory() as session:
        games = {
            game.nba_game_id: game
            for game in upcoming_games(session, NOW, NOW + WINDOW + timedelta(days=1))
        }
        ratings = EloMov1().replay(final_games(session, REPLAY_FROM_SEASON))

    _report(world)

    rows = predictions_by_game(world.engine, world.model_id)
    for game_id, tipoff, home, away in UPCOMING:
        game = games[game_id]
        forecast = EloMov1().predict(game, ratings)
        row = rows[game_id]
        assert row.model_id == world.model_id
        assert row.season == SEASON
        assert row.home_team_id == world.teams[home]
        assert row.away_team_id == world.teams[away]
        assert row.tipoff_at == lock_at(game) == tipoff
        assert row.home_win_prob in quantize(forecast.home_win_prob, "0.0001")
        assert row.expected_margin in quantize(forecast.expected_margin, "0.1")
        assert row.expected_total is None
        assert row.inputs == json_safe(forecast.inputs)
        assert set(row.inputs) == {
            "home_rating",
            "away_rating",
            "home_advantage",
            "home_last_game",
            "away_last_game",
            "last_game",
        }
        assert row.computed_at == NOW
        assert row.status == "open"
        assert row.home_won is None


def test_a_rerun_with_the_same_data_writes_nothing(world):
    _report(world)
    predictions = prediction_rows(world.engine)
    ratings = stored_ratings(world.engine, world.model_id)
    backtests = backtest_rows(world.engine, world.model_id)

    report = _report(world)

    assert report_fields(report) == {
        "model_key": ELO_KEY,
        "games_replayed": len(HISTORY),
        "ratings_written": 0,
        "ratings_rewritten": False,
        "backtest_stored": False,
        "inserted": 0,
        "refreshed": 0,
        "unchanged": len(UPCOMING),
        "skipped_locked": 0,
    }
    # Row versions included: an UPDATE writing equal values would show.
    assert prediction_rows(world.engine) == predictions
    assert stored_ratings(world.engine, world.model_id) == ratings
    assert backtest_rows(world.engine, world.model_id) == backtests
    assert len(backtests) == 1


def test_a_new_result_refreshes_the_coming_forecast_before_tip_off(world):
    _report(world)
    before = predictions_by_game(world.engine, world.model_id)
    _add_h7(world)

    # A later now than the first run, so a refreshed computed_at can be later.
    report = _report(world, LATER)

    after = predictions_by_game(world.engine, world.model_id)
    assert set(after) == set(before) == {U1, U2}
    assert count(world.engine, "model_predictions") == len(UPCOMING)
    row = after[U1]
    assert row.id == before[U1].id
    assert row.home_win_prob != before[U1].home_win_prob
    assert row.computed_at == LATER > before[U1].computed_at
    assert row.inputs["last_game"] == H7
    assert report.inserted == 0
    assert report.refreshed == 2  # last_game moved for every forecast
    assert report.unchanged == 0


def test_a_row_whose_tip_off_passed_is_never_written(world, caplog):
    caplog.set_level(logging.DEBUG)
    postponed = 22600730
    # The schedule now shows the game 2 days out; its prediction locked at
    # its old tip-off, 1 hour before NOW (and before the database clock).
    _schedule(world, postponed, NOW + timedelta(days=2), home="B", away="C")
    locked_id = add_stored_prediction(
        world.engine,
        model_id=world.model_id,
        nba_game_id=postponed,
        home=world.teams["B"],
        away=world.teams["C"],
        tipoff_at=NOW - timedelta(hours=1),
    )
    before = prediction_rows(world.engine)[locked_id]

    report = _report(world)

    assert report.skipped_locked == 1
    assert report.inserted == len(UPCOMING)  # the run went on
    assert prediction_rows(world.engine)[locked_id] == before
    assert _logged(caplog, str(postponed))
    assert [row.id for row in predictions_by_game(world.engine, world.model_id).values()].count(
        locked_id
    ) == 1

    with pytest.raises(DBAPIError, match="model_prediction_locked"), world.clock.begin() as conn:
        conn.execute(
            text("UPDATE model_predictions SET home_win_prob = 0.5 WHERE id = :id"),
            {"id": locked_id},
        )


# ------------------------------------------------------------- statement count


def _statements_for(db, upcoming: int) -> int:
    """With ratings already stored, the run's statements for `upcoming`
    coming games."""
    world = _build(db, upcoming=())
    _report(world)
    assert count(world.engine, "team_ratings") > 0
    for n in range(upcoming):
        home, away = ("A", "B") if n % 2 == 0 else ("C", "D")
        _schedule(world, 22600800 + n, NOW + timedelta(days=1, hours=2 * n), home, away)
    statements: list[str] = []

    def _record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(world.clock, "before_cursor_execute", _record)
    try:
        report = _report(world)
    finally:
        event.remove(world.clock, "before_cursor_execute", _record)
    assert report.inserted == upcoming
    assert report.ratings_written == 0
    return len(statements)


def test_the_forecast_step_issues_the_same_statements_for_2_and_12_games(db):
    assert _statements_for(db, 2) == _statements_for(db, 12)


# ------------------------------------------------------------- connection rule

_PACKAGE = Path(importlib.import_module("app.predictions").__file__).resolve().parent
_TABLE_USE = re.compile(
    r"\b(from|join|into|update|table|truncate)\s+\"?(scheduled_games|games)\b", re.IGNORECASE
)


def _docstring_nodes(tree: ast.AST) -> set[int]:
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
            body = node.body
            if (
                body
                and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)
            ):
                found.add(id(body[0].value))
    return found


def _names_a_table(value: object, node_id: int, docstrings: set[int]) -> bool:
    if not isinstance(value, str) or node_id in docstrings:
        return False
    return value.strip() == "scheduled_games" or bool(_TABLE_USE.search(value))


def _offences(source: str) -> list[str]:
    """Imports of app.events.models, and code strings (not docstrings or
    comments) naming the games or scheduled_games table."""
    tree = ast.parse(source)
    docstrings = _docstring_nodes(tree)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [a.name for a in node.names if a.name.startswith("app.events.models")]
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            names = {alias.name for alias in node.names}
            if module.startswith("app.events.models") or (
                module == "app.events" and "models" in names
            ):
                found.append(module)
        elif isinstance(node, ast.Constant) and _names_a_table(node.value, id(node), docstrings):
            found.append(node.value)
    return found


def test_the_scan_catches_each_offence():
    for source in (
        "import app.events.models",
        "from app.events.models import Game",
        "from app.events import models",
        "q = text('SELECT * FROM games WHERE id = 1')",
        "q = text('SELECT 1 FROM picks p JOIN scheduled_games s ON true')",
        "t = table('scheduled_games')",
        "q = f'UPDATE games SET x = {y}'",
    ):
        assert _offences(source), source
    for source in (
        '"""Reads final games through app.events.models never; FROM games is prose."""',
        "from app.events.service import final_games, upcoming_games",
        "line = f'{n} games replayed'",
    ):
        assert not _offences(source), source


def test_no_predictions_source_imports_events_models_or_names_its_tables():
    files = sorted(_PACKAGE.rglob("*.py"))
    assert "live.py" in {path.name for path in files}
    offenders = {
        str(path.relative_to(_PACKAGE)): found
        for path in files
        if (found := _offences(path.read_text(encoding="utf-8")))
    }
    assert offenders == {}

"""PREDICTIONS-009: backend/scripts/predictions_run.py forecast.

`forecast` calls app.predictions.live.refresh_forecasts with the current UTC
time, commits, and prints each report's line (one per live model, starting
with its key); it exits 0. Run in process, `main(argv) -> int`, against
testcontainers Postgres, with DATABASE_URL carrying the fixed clock's search
path. The clock is set to the real now (the script passes the current time),
and refresh_forecasts is wrapped on app.predictions.live and, if the script
imported the name, on the script too, to see the `now` it was given.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote

import pytest

from app.dependencies import get_settings
from app.predictions import live
from tests.predictions import db_clock, support
from tests.predictions.live_support import (
    ELO_KEY,
    add_elo,
    count,
    eastern,
    predictions_by_game,
)

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from scripts import predictions_run

COMING = 22600402
SEASON = "2026-27"
_CLOCK_OPTIONS = "?options=" + quote(
    f"-c search_path=test_clock,pg_catalog,public {support.TIMEOUT_OPTIONS}"
)


@pytest.fixture(scope="module")
def db(postgres_url):
    database = support.create_timed_schema(postgres_url)
    yield database
    support.drop_schema(database)


@pytest.fixture()
def cli(db, postgres_url, monkeypatch):
    """Two finals in the past, one game in 2 days, the live elo-mov-1 row,
    the clock at the real now."""
    now = datetime.now(UTC).replace(microsecond=0)
    support.reset(db.engine)
    db_clock.set_clock(db.engine, now)
    home, away = support.add_teams(db.engine)
    model_id = add_elo(db.engine)
    for game, days_ago in ((22600401, 9), (22600403, 4)):
        support.add_result(
            db.engine,
            game,
            eastern(now - timedelta(days=days_ago)),
            home=home,
            away=away,
            home_score=108,
            away_score=100 + days_ago,
            season=SEASON,
        )
    support.add_scheduled(
        db.engine, COMING, eastern(now + timedelta(days=2)), home=home, away=away, season=SEASON
    )
    monkeypatch.setenv("DATABASE_URL", postgres_url + _CLOCK_OPTIONS)
    get_settings.cache_clear()
    calls: list[datetime] = []
    real = live.refresh_forecasts

    def recording(session, *, now):
        calls.append(now)
        return real(session, now=now)

    monkeypatch.setattr(live, "refresh_forecasts", recording)
    monkeypatch.setattr(predictions_run, "refresh_forecasts", recording, raising=False)
    yield SimpleNamespace(engine=db.engine, model_id=model_id, calls=calls)
    get_settings.cache_clear()


def _main(argv: list[str]) -> int | str | None:
    try:
        return predictions_run.main(argv)
    except SystemExit as exc:
        return exc.code


def test_forecast_refreshes_with_the_current_utc_time_commits_and_prints(cli, capsys):
    before = datetime.now(UTC)

    assert _main(["forecast"]) in (0, None)

    after = datetime.now(UTC)
    (now,) = cli.calls
    assert now.utcoffset() == timedelta(0)
    assert before <= now <= after
    lines = capsys.readouterr().out.splitlines()
    assert len([line for line in lines if line.startswith(f"{ELO_KEY}:")]) == 1
    # Committed: visible on another connection.
    row = predictions_by_game(cli.engine, cli.model_id)[COMING]
    assert row.status == "open"
    assert row.computed_at == now
    assert count(cli.engine, "team_ratings") == 4


def test_forecast_rerun_prints_the_line_and_writes_nothing_new(cli, capsys):
    assert _main(["forecast"]) in (0, None)
    first = predictions_by_game(cli.engine, cli.model_id)
    capsys.readouterr()

    assert _main(["forecast"]) in (0, None)

    assert predictions_by_game(cli.engine, cli.model_id) == first
    lines = capsys.readouterr().out.splitlines()
    assert len([line for line in lines if line.startswith(f"{ELO_KEY}:")]) == 1

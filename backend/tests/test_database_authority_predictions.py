"""The runtime login can run the predictions batch's forecast step.

Track 50 staged a least-privilege runtime login (`runtime_grants_50.sql`);
track 41's forecast step (`app.predictions.live.refresh_forecasts`), merged
in parallel, writes tables that grant left read-only, so production's first
forecast run after both deployed failed on 2026-12-03 with
`permission denied for table team_ratings`.

This runs the real step as `fanwire_runtime` after the production migration
runner (`app.migrate.handler`) installs the grants: the first run appends
`team_ratings`, stores the `prediction_backtests` row and inserts an `open`
`model_predictions` row; after a past result is corrected, the second run
rewrites the model's `team_ratings` (delete, then insert) and refreshes the
open prediction. Only production code grants anything; the fixture only
creates the login, as provisioning does (`test_database_authority.py`).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session

from app import migrate
from app.predictions import live
from tests.predictions import support
from tests.predictions.live_support import eastern

UPCOMING = 22600601
HISTORY = (
    (22500001, datetime(2026, 1, 5, 19, 30), 110, 100),
    (22500002, datetime(2026, 1, 7, 19, 30), 98, 104),
    (22500003, datetime(2026, 2, 1, 19, 30), 120, 90),
)


@pytest.fixture()
def engines(postgres_url, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    owner = create_engine(postgres_url)
    with owner.begin() as conn:
        conn.exec_driver_sql("DROP SCHEMA public CASCADE")
        conn.exec_driver_sql("CREATE SCHEMA public")
        conn.exec_driver_sql("CREATE ROLE fanwire_runtime LOGIN PASSWORD 'fixture-password'")
    runtime = create_engine(
        make_url(postgres_url).set(username="fanwire_runtime", password="fixture-password")
    )
    try:
        yield owner, runtime
    finally:
        runtime.dispose()
        with owner.begin() as conn:
            conn.exec_driver_sql("DROP OWNED BY fanwire_runtime")
            conn.exec_driver_sql("DROP ROLE fanwire_runtime")
        owner.dispose()


def _forecast(runtime, now: datetime):
    with Session(runtime) as session:
        assert session.scalar(text("SELECT current_user")) == "fanwire_runtime"
        reports = live.refresh_forecasts(session, now=now)
        session.commit()
    assert [report.model_key for report in reports] == ["elo-mov-1"]
    return reports[0]


def test_the_runtime_login_runs_the_forecast_step(engines):
    owner, runtime = engines
    migrate.handler({}, None)  # registers elo-mov-1 as live and installs the grants
    now = datetime.now(UTC).replace(microsecond=0)
    home, away = support.add_teams(owner)
    for nba_game_id, played, home_score, away_score in HISTORY:
        support.add_result(
            owner,
            nba_game_id,
            played,
            home=home,
            away=away,
            home_score=home_score,
            away_score=away_score,
            season="2025-26",
        )
    support.add_scheduled(owner, UPCOMING, eastern(now + timedelta(days=2)), home=home, away=away)

    first = _forecast(runtime, now)

    assert first.ratings_written == 2 * len(HISTORY)
    assert first.backtest_stored is True
    assert first.inserted == 1

    # A corrected past result makes the next run rewrite every rating and
    # refresh the coming game's forecast.
    support.change_result(owner, HISTORY[1][0], home_score=120, away_score=90)

    second = _forecast(runtime, now + timedelta(minutes=5))

    assert second.ratings_rewritten is True
    assert second.ratings_written == 2 * len(HISTORY)
    assert second.refreshed == 1
    with owner.connect() as conn:
        assert conn.scalar(text("SELECT count(*) FROM team_ratings")) == 2 * len(HISTORY)
        assert conn.scalar(text("SELECT count(*) FROM prediction_backtests")) == 1
        assert conn.scalar(text("SELECT count(*) FROM model_predictions")) == 1

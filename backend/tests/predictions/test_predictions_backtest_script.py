"""PREDICTIONS-008: backend/scripts/predictions_backtest.py end to end.

Run in process, `main(argv) -> int`, with DATABASE_URL pointing at the
testcontainers database: two teams and four completed games, one in 2003-04,
one in 2004-05 and two in 2005-06. The script reads through
`app.events.service.final_games`, prints the report and writes nothing: the
three tables a batch would write stay empty.
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pytest
from sqlalchemy import text

from app.dependencies import get_settings
from tests.predictions import support

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from scripts import predictions_backtest

HEADINGS = [
    "new franchises (started at 1300):",
    "overall",
    "by game type",
    "by season",
    "calibration",
    "elapsed",
]


@pytest.fixture(scope="module")
def db(postgres_url):
    db = support.create_timed_schema(postgres_url)
    yield db
    support.drop_schema(db)


@pytest.fixture()
def seeded(db, postgres_url, monkeypatch):
    support.reset(db.engine)
    home, away = support.add_teams(db.engine)
    games = [
        (20300001, datetime(2003, 11, 1, 19, 30), "2003-04", home, away, 101, 95),
        (20400001, datetime(2004, 11, 2, 19, 30), "2004-05", away, home, 99, 104),
        (20500001, datetime(2005, 11, 3, 19, 30), "2005-06", home, away, 110, 100),
        (20500002, datetime(2005, 11, 5, 19, 30), "2005-06", away, home, 108, 102),
    ]
    for nba_game_id, played, season, h, a, hs, as_ in games:
        support.add_result(
            db.engine,
            nba_game_id,
            played,
            home=h,
            away=a,
            home_score=hs,
            away_score=as_,
            season=season,
        )
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    get_settings.cache_clear()
    yield db
    get_settings.cache_clear()


def _main(argv: list[str]) -> int | str | None:
    try:
        return predictions_backtest.main(argv)
    except SystemExit as exc:
        return exc.code


def _count(engine, table: str) -> int:
    with engine.connect() as conn:
        return conn.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()


def test_the_backtest_prints_the_report_and_writes_nothing(seeded, capsys):
    assert _main(["--model", "elo-mov-1"]) in (0, None)

    out = capsys.readouterr().out
    lines = out.splitlines()
    assert lines, "the script printed nothing"
    assert "elo-mov-1" in lines[0]
    positions = []
    for heading in HEADINGS:
        found = [i for i, line in enumerate(lines) if i > 0 and line.strip().startswith(heading)]
        assert found, f"heading {heading!r} missing from:\n{out}"
        positions.append(found[0])
    assert positions == sorted(positions), f"headings out of order:\n{out}"
    # The one scored season has a row.
    assert any(line.strip().startswith("2005-06") for line in lines[positions[3] :])

    for table in ("prediction_backtests", "team_ratings", "model_predictions"):
        assert _count(seeded.engine, table) == 0, table

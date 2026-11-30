"""PREDICTIONS-005: backend/scripts/measure_predictions_boards.py at a tiny scale.

The script seeds a season of users, follows, settled picks and their ledger
rows (refusing unless ENVIRONMENT is exactly development or perf, idempotent,
in its own id ranges: teams 9_500_000_000 + n, games 9_510_000_000 + n,
users with cognito_sub predperf-user-<n>, 90 percent verified), ANALYZEs,
then times warm in-process calls of four boards and prints p50 and p95 per
board. Run the way tests/test_seed_perf.py runs seed_perf.py: as
`python scripts/measure_predictions_boards.py --users 20 --picks 5`, cwd
backend/, DATABASE_URL pointing at a migrated database of its own.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
import sqlalchemy
from alembic.config import Config
from sqlalchemy import text

from alembic import command
from app.db import make_engine

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_SCRIPT = _BACKEND_DIR / "scripts" / "measure_predictions_boards.py"
_TABLES = ("users", "follows", "teams", "games", "scheduled_games", "picks", "points_ledger")
_BOARDS = (
    "points/month/global",
    "points/season/global",
    "beat_model/season/global",
    "points/month/following",
)
_USERS = 20
_PICKS = 5


@contextmanager
def _migrated_database(server, name: str) -> Iterator[str]:
    admin_url = server.get_connection_url().replace("psycopg2", "psycopg")
    admin = sqlalchemy.create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}"'))
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    url = admin_url.rsplit("/", 1)[0] + "/" + name
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DATABASE_URL", url)
        mp.delenv("ENVIRONMENT", raising=False)
        mp.delenv("PERF_JWKS_PATH", raising=False)
        command.upgrade(Config(str(_BACKEND_DIR / "alembic.ini")), "head")
    try:
        yield url
    finally:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


def _run(url: str, environment: str | None) -> subprocess.CompletedProcess[str]:
    # A missing script also exits non-zero and writes nothing; that is not a
    # refusal, so it must not pass as one.
    assert _SCRIPT.is_file(), f"{_SCRIPT} does not exist"
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.pop("ENVIRONMENT", None)
    env.pop("PERF_JWKS_PATH", None)
    env["DATABASE_URL"] = url
    if environment is not None:
        env["ENVIRONMENT"] = environment
    return subprocess.run(
        [sys.executable, str(_SCRIPT), "--users", str(_USERS), "--picks", str(_PICKS)],
        check=False,
        cwd=_BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )


def _query(url: str, sql: str) -> list:
    engine = make_engine(url)
    try:
        with engine.connect() as conn:
            return list(conn.execute(text(sql)))
    finally:
        engine.dispose()


def _counts(url: str) -> dict[str, int]:
    return {table: _query(url, f"SELECT count(*) FROM {table}")[0][0] for table in _TABLES}


# --------------------------------------------------------------- refusal


@pytest.fixture(scope="module")
def empty_db(_postgres_server):
    with _migrated_database(_postgres_server, "t_measure_boards_refusal") as url:
        yield url


@pytest.mark.parametrize("environment", [None, "", "production", "Perf", "staging", " perf"])
def test_refuses_outside_development_and_perf_and_writes_nothing(empty_db, environment):
    result = _run(empty_db, environment)
    assert result.returncode != 0
    assert "ENVIRONMENT" in result.stdout + result.stderr
    assert _counts(empty_db) == dict.fromkeys(_TABLES, 0)


# ------------------------------------------------------------ a tiny run


@pytest.fixture(scope="module")
def measured(_postgres_server):
    with _migrated_database(_postgres_server, "t_measure_boards_seeded") as url:
        first = _run(url, "perf")
        assert first.returncode == 0, first.stdout + first.stderr
        yield {"url": url, "output": first.stdout, "counts": _counts(url)}


def test_prints_p50_and_p95_for_every_board(measured):
    lines = measured["output"].splitlines()
    for board in _BOARDS:
        matching = [line for line in lines if board in line]
        assert matching, f"{board} missing from:\n{measured['output']}"
        assert any(
            re.search(r"p50\D*\d", line) and re.search(r"p95\D*\d", line) for line in matching
        ), board


def test_seeds_its_users_in_its_own_range(measured):
    subs = [row[0] for row in _query(measured["url"], "SELECT cognito_sub FROM users")]
    numbers = sorted(
        int(match.group(1)) for sub in subs if (match := re.fullmatch(r"predperf-user-(\d+)", sub))
    )
    assert numbers == list(range(1, _USERS + 1))
    assert len(subs) == _USERS


def test_ninety_percent_are_verified(measured):
    (row,) = _query(measured["url"], "SELECT count(*) FROM users WHERE email_verified")
    assert row[0] == _USERS * 9 // 10


def test_every_user_follows_others(measured):
    rows = _query(
        measured["url"],
        "SELECT u.id, count(f.followed_user_id) FROM users u "
        "LEFT JOIN follows f ON f.follower_user_id = u.id GROUP BY u.id",
    )
    assert len(rows) == _USERS
    assert all(1 <= n <= 50 for _, n in rows), rows


def test_teams_and_games_are_in_their_own_id_ranges(measured):
    url = measured["url"]
    (teams,) = _query(
        url,
        "SELECT count(*), count(*) FILTER (WHERE nba_team_id BETWEEN 9500000001 AND 9509999999) "
        "FROM teams",
    )
    assert teams[0] > 0
    assert teams[0] == teams[1]
    (games,) = _query(
        url,
        "SELECT count(*), "
        "count(*) FILTER (WHERE nba_game_id BETWEEN 9510000001 AND 9519999999) "
        "FROM picks",
    )
    assert games[0] == games[1]


def test_every_user_has_its_settled_picks_in_one_season(measured):
    url = measured["url"]
    rows = _query(
        url,
        "SELECT user_id, count(*), count(*) FILTER (WHERE status IN ('won', 'lost')) "
        "FROM picks GROUP BY user_id",
    )
    assert len(rows) == _USERS
    assert all(total == settled == _PICKS for _, total, settled in rows), rows
    (seasons,) = _query(url, "SELECT count(DISTINCT season) FROM picks")
    assert seasons[0] == 1


def test_the_ledger_matches_the_settled_picks(measured):
    rows = _query(
        measured["url"],
        "SELECT p.status, p.points_if_correct, coalesce(sum(l.delta), 0) FROM picks p "
        "LEFT JOIN points_ledger l ON l.pick_id = p.id GROUP BY p.id, p.status, p.points_if_correct",
    )
    assert any(status == "won" for status, _, _ in rows)
    for status, points, total in rows:
        assert total == (points if status == "won" else 0), (status, points, total)


def test_a_second_run_adds_no_rows(measured):
    second = _run(measured["url"], "perf")
    assert second.returncode == 0, second.stdout + second.stderr
    assert _counts(measured["url"]) == measured["counts"]

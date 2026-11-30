"""A fixed database clock for the predictions tests (PREDICTIONS-002..005).

Postgres searches `pg_catalog` first only when the search path does not name
it. An engine whose path is `test_clock, pg_catalog, public` therefore
resolves every unqualified `now()` - in the code's statements and inside the
model_predictions trigger - to `test_clock.now()`, which reads one row the
test sets.

Two rules follow (task brief, "The fixed database clock"):

- Create tables with a normal engine, never the clock engine, or
  `CREATE TABLE` lands in `test_clock`, the first schema on the path.
- `now()` is the only spelling the clock catches. `CURRENT_TIMESTAMP`,
  `func.current_timestamp()` and column server defaults (bound to
  `pg_catalog.now()` when the table was created) keep the real clock.
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy
from sqlalchemy import Engine, text

_SEARCH_PATH = "test_clock,pg_catalog,public"


def install(engine: Engine) -> None:
    """Create the clock schema, its one-row table and `test_clock.now()`.

    Idempotent; run on a normal engine once per test schema.
    """
    with engine.begin() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS test_clock"))
        conn.execute(text("CREATE TABLE IF NOT EXISTS test_clock.frozen (at timestamptz NOT NULL)"))
        conn.execute(
            text(
                "CREATE OR REPLACE FUNCTION test_clock.now() RETURNS timestamptz "
                "LANGUAGE sql STABLE AS 'SELECT at FROM test_clock.frozen LIMIT 1'"
            )
        )


def clock_engine(url: str) -> Engine:
    """The engine the code under test uses: its `now()` is the fixed clock."""
    return sqlalchemy.create_engine(url, connect_args={"options": f"-c search_path={_SEARCH_PATH}"})


def set_clock(engine: Engine, instant: datetime) -> None:
    """Fix the clock at `instant` (timezone-aware) for every later statement."""
    if instant.tzinfo is None:
        raise ValueError("set_clock needs a timezone-aware instant")
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM test_clock.frozen"))
        conn.execute(text("INSERT INTO test_clock.frozen (at) VALUES (:at)"), {"at": instant})

"""Empties the database between the tests of one file.

Dropping and re-creating the 29 tables around every test took about 0.5 s, and it was most
of the suite's time. A file keeps its tables instead: `create_all` finds them there, and this
removes the rows and restarts the ids, which is all that a test can have changed. A file whose
tests change the tables themselves must use `Base.metadata.drop_all`.

It deletes the rows. TRUNCATE gives every table and index a new file, however few rows there
were, and took at least three times as long. Deleted rows keep their space until a VACUUM, and
the test server never runs one by itself (conftest.py), so new rows still come after them in the
order they were written. A table that has grown large is truncated, so the space stays small.

The database is still a new one for each file (`postgres_url` in conftest.py), so no file ever
sees the tables of another.
"""

from sqlalchemy import Engine, text

from app.db import Base

_LARGE_BYTES = 1_000_000
_RESTART_USED_IDS = text("""
    SELECT setval(format('%I.%I', schemaname, sequencename)::regclass, start_value, false)
    FROM pg_sequences
    WHERE schemaname = 'public' AND last_value IS NOT NULL
""")


def clear_tables(engine: Engine, lock_timeout_ms: int = 10_000) -> None:
    names = [f'"{table.name}"' for table in Base.metadata.sorted_tables]
    with engine.begin() as connection:
        # A session that a test left open would make this wait for ever.
        connection.execute(text(f"SET LOCAL lock_timeout = {int(lock_timeout_ms)}"))
        connection.execute(text(f"LOCK TABLE {', '.join(names)} IN ACCESS EXCLUSIVE MODE"))
        has_rows = ", ".join(f"EXISTS (SELECT 1 FROM {name})" for name in names)
        size = ", ".join(f"pg_relation_size('{name}')" for name in names)
        filled = connection.execute(text(f"SELECT ARRAY[{has_rows}], ARRAY[{size}]")).one()
        # No triggers and no foreign key checks: every table ends up empty.
        statements = ["SET LOCAL session_replication_role = replica"]
        for name, rows, size_bytes in zip(names, *filled, strict=True):
            if size_bytes > _LARGE_BYTES:
                statements.append(f"TRUNCATE {name} CASCADE")
            elif rows:
                statements.append(f"DELETE FROM {name}")
        connection.exec_driver_sql("; ".join(statements))
        # An id is also used up by a row that was deleted or rolled back.
        connection.execute(_RESTART_USED_IDS)

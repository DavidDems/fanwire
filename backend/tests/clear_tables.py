"""Empties the database between the tests of one file.

Dropping and re-creating the 29 tables around every test took about 0.5 s, and it was most
of the suite's time. A file keeps its tables instead: `create_all` finds them there, and this
removes the rows and restarts the ids, which is all that a test can have changed. A file whose
tests change the tables themselves must use `Base.metadata.drop_all`.

The database is still a new one for each file (`postgres_url` in conftest.py), so no file ever
sees the tables of another.
"""

from sqlalchemy import Engine, text

from app.db import Base


def clear_tables(engine: Engine, lock_timeout_ms: int = 10_000) -> None:
    names = ", ".join(f'"{table.name}"' for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        # A session that a test left open would make this wait for ever.
        connection.execute(text(f"SET LOCAL lock_timeout = {int(lock_timeout_ms)}"))
        connection.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))

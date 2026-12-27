"""Builds a file's rows once and gives each later test its own copy of them.

A test still starts from empty tables and gets every row, with the same ids, so it may change
them. The copy stays inside PostgreSQL (`INSERT ... SELECT` from a schema beside `public`),
which is much faster than building the rows one by one again.
"""

from collections.abc import Callable
from copy import deepcopy
from typing import Any

from sqlalchemy import Engine, Table, text
from sqlalchemy.orm import Session

from app.db import Base, make_session_factory


class SavedRows:
    """One for each file (a module fixture): the rows are saved in the file's own database."""

    def __init__(self) -> None:
        self._saved: dict[Callable[[Session], Any], tuple[str, list[Table], Any]] = {}

    def load[T](self, engine: Engine, build: Callable[[Session], T]) -> T:
        """The rows `build` writes, committed, and what it returned. The tables must be empty."""
        if build in self._saved:
            schema, tables, result = self._saved[build]
            _restore(engine, schema, tables)
        else:
            with make_session_factory(engine)() as session:
                result = build(session)
                session.commit()
            schema = f"saved_{len(self._saved)}"
            self._saved[build] = schema, _save(engine, schema), result
        return deepcopy(result)


def _save(engine: Engine, schema: str) -> list[Table]:
    filled = []
    with engine.begin() as connection:
        connection.execute(text(f"CREATE SCHEMA {schema}"))
        for table in Base.metadata.sorted_tables:
            if connection.scalar(text(f'SELECT EXISTS (SELECT 1 FROM "{table.name}")')):
                connection.execute(
                    text(f'CREATE TABLE {schema}."{table.name}" AS TABLE "{table.name}"')
                )
                filled.append(table)
    return filled


def _restore(engine: Engine, schema: str, tables: list[Table]) -> None:
    with engine.begin() as connection:
        # No triggers and no foreign key checks: these rows have passed them once.
        connection.execute(text("SET LOCAL session_replication_role = replica"))
        for table in tables:
            columns = ", ".join(f'"{c.name}"' for c in table.columns if c.computed is None)
            connection.execute(
                text(
                    f'INSERT INTO "{table.name}" ({columns}) OVERRIDING SYSTEM VALUE '
                    f'SELECT {columns} FROM {schema}."{table.name}"'
                )
            )
            for column in table.columns:
                if column.identity is not None:
                    connection.execute(
                        text(
                            f"SELECT setval(pg_get_serial_sequence('{table.name}', "
                            f'\'{column.name}\'), max("{column.name}")) FROM "{table.name}"'
                        )
                    )

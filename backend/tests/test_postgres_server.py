"""The tests' PostgreSQL does not wait for the disk (its data is thrown away after the run) and
never vacuums by itself (tests/clear_tables.py)."""

import pytest
from sqlalchemy import create_engine, text


@pytest.mark.parametrize(
    "setting", ["fsync", "synchronous_commit", "full_page_writes", "autovacuum"]
)
def test_the_test_server_has_the_setting_off(postgres_url, setting):
    engine = create_engine(postgres_url)
    with engine.connect() as connection:
        value = connection.scalar(text(f"SHOW {setting}"))
    engine.dispose()
    assert value == "off"

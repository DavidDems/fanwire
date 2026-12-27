"""tests/clear_tables.py leaves what a dropped and re-created schema would: no rows, ids from 1."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import func, inspect, select, text

from app.db import Base, make_engine, make_session_factory
from app.media.models import Media, MediaStatus
from app.users.models import Follow, User
from tests.clear_tables import clear_tables


@pytest.fixture()
def engine(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield engine
    clear_tables(engine)
    engine.dispose()


def _user(name):
    return User(cognito_sub=f"sub-{name}", username=name, date_of_birth=date(1990, 1, 1))


def _fill(engine):
    with make_session_factory(engine)() as session:
        users = [_user("alice"), _user("bob")]
        session.add_all(users)
        session.flush()
        session.add(Follow(follower_user_id=users[0].id, followed_user_id=users[1].id))
        session.add(
            Media(uploader_id=users[0].id, s3_key_quarantine="k", status=MediaStatus.UPLOADED)
        )
        session.commit()
        return [user.id for user in users]


def test_every_table_is_emptied_whatever_points_at_it(engine):
    _fill(engine)
    clear_tables(engine)
    with engine.connect() as connection:
        rows = {
            table.name: connection.scalar(select(func.count()).select_from(table))
            for table in Base.metadata.sorted_tables
        }
    assert set(rows.values()) == {0}, {name for name, count in rows.items() if count}


def test_ids_start_again_from_one(engine):
    assert _fill(engine) == [1, 2]
    clear_tables(engine)
    assert _fill(engine) == [1, 2]


def test_an_id_used_by_a_row_that_never_stayed_starts_again_too(engine):
    with make_session_factory(engine)() as session:
        session.add(_user("rolled_back"))
        session.flush()
        session.rollback()
    clear_tables(engine)
    assert _fill(engine) == [1, 2]


def test_a_table_that_grew_large_gives_its_space_back(engine):
    def size():
        with engine.connect() as connection:
            return connection.scalar(text("SELECT pg_relation_size('users')"))

    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users (cognito_sub, username, date_of_birth) "
                "SELECT 'sub-' || n, 'user_' || n, '1990-01-01' FROM generate_series(1, 20000) n"
            )
        )
    assert size() > 1_000_000
    clear_tables(engine)
    assert size() == 0


def test_the_tables_stay(engine):
    before = set(inspect(engine).get_table_names())
    clear_tables(engine)
    assert set(inspect(engine).get_table_names()) == before == set(Base.metadata.tables)


def test_a_connection_left_open_by_a_test_fails_loudly_and_soon(engine):
    # drop_all would wait for ever on it; a hung suite names no test.
    with engine.connect() as connection:
        connection.execute(select(User.id)).all()
        started = datetime.now(UTC)
        with pytest.raises(Exception, match="lock timeout"):
            clear_tables(engine, lock_timeout_ms=200)
        assert (datetime.now(UTC) - started).total_seconds() < 5

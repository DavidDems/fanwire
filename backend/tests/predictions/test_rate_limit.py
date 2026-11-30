"""PREDICTIONS-003: the 300-an-hour per-user pick limit (ADR 0040 item 3).

app.predictions.rate_limit: PickRateLimiter (abc.ABC) with
is_allowed(user_id) -> bool; PickCountRateLimiter(session, per_hour), one
statement counting the user's picks rows whose updated_at > now() - 1 hour
(strict, every status), allowed while the count is below per_hour; and
FakePickRateLimiter(verdict). Settings.pick_rate_limit_per_hour is a
PositiveInt, 300 by default; app.predictions.dependencies.get_pick_rate_limiter
wires the real limiter.

Rows are written with the normal engine at explicit instants; the limiter
runs on the fixed-clock engine (tests/predictions/db_clock.py), so "exactly
one hour old" is exact.
"""

from __future__ import annotations

import abc
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from pydantic import ValidationError
from sqlalchemy import event, text
from sqlalchemy.orm import Session

from app.predictions.dependencies import get_pick_rate_limiter
from app.predictions.rate_limit import (
    FakePickRateLimiter,
    PickCountRateLimiter,
    PickRateLimiter,
)
from app.settings import Settings
from tests.predictions import db_clock, support

NOW = datetime(2027, 1, 15, 12, 0, tzinfo=UTC)
_STATUSES = ("open", "won", "lost", "void")


@pytest.fixture(scope="module")
def db(postgres_url):
    db = support.create_schema(postgres_url)
    yield db
    support.drop_schema(db)


@pytest.fixture()
def world(db):
    support.reset(db.engine)
    home, _away = support.add_teams(db.engine)
    picker = support.add_user(db.engine, "picker")
    other = support.add_user(db.engine, "other")
    db_clock.set_clock(db.engine, NOW)
    with Session(db.clock) as session:
        yield SimpleNamespace(
            engine=db.engine,
            clock=db.clock,
            session=session,
            home=home,
            picker=picker.id,
            other=other.id,
        )


def _place(world, user_id: int, count: int, updated_at: datetime, *, first_game: int = 1) -> None:
    """`count` picks of `user_id`, one per game, every status in turn, all
    updated at `updated_at`; created and settled long before."""
    with world.engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO picks (user_id, nba_game_id, season, game_date, picked_side, "
                "picked_team_id, points_if_correct, status, created_at, updated_at) "
                "SELECT :user_id, 22600000 + :first + i, '2026-27', DATE '2027-01-15', 'home', "
                ":team, 10, (ARRAY['open','won','lost','void'])[1 + i % 4], :created, :updated "
                "FROM generate_series(0, :count - 1) AS i"
            ),
            {
                "user_id": user_id,
                "first": first_game,
                "team": world.home,
                "created": updated_at - timedelta(days=3),
                "updated": updated_at,
                "count": count,
            },
        )


# ------------------------------------------------------------------ the count


def test_299_rows_in_the_last_hour_are_allowed(world):
    _place(world, world.picker, 299, NOW - timedelta(minutes=59))
    assert PickCountRateLimiter(world.session, per_hour=300).is_allowed(world.picker) is True


def test_300_rows_in_the_last_hour_are_refused(world):
    _place(world, world.picker, 300, NOW - timedelta(minutes=59))
    assert PickCountRateLimiter(world.session, per_hour=300).is_allowed(world.picker) is False


def test_every_status_counts(world):
    for offset, status in enumerate(_STATUSES):
        support.add_pick(
            world.engine,
            user_id=world.picker,
            nba_game_id=22609000 + offset,
            team_id=world.home,
            status=status,
            updated_at=NOW - timedelta(seconds=1),
        )
    limiter = PickCountRateLimiter(world.session, per_hour=4)
    assert limiter.is_allowed(world.picker) is False
    assert PickCountRateLimiter(world.session, per_hour=5).is_allowed(world.picker) is True


def test_a_row_exactly_one_hour_old_is_not_counted(world):
    _place(world, world.picker, 299, NOW - timedelta(minutes=59))
    _place(world, world.picker, 1, NOW - timedelta(hours=1), first_game=1000)
    assert PickCountRateLimiter(world.session, per_hour=300).is_allowed(world.picker) is True


def test_a_row_a_microsecond_under_one_hour_old_is_counted(world):
    _place(world, world.picker, 299, NOW - timedelta(minutes=59))
    _place(
        world,
        world.picker,
        1,
        NOW - timedelta(hours=1) + timedelta(microseconds=1),
        first_game=1000,
    )
    assert PickCountRateLimiter(world.session, per_hour=300).is_allowed(world.picker) is False


def test_a_settled_pick_counts_only_by_its_updated_at(world):
    # Picked two hours ago, settled a minute ago: its status changed, its
    # updated_at did not, so it is not a write in the last hour.
    support.add_pick(
        world.engine,
        user_id=world.picker,
        nba_game_id=22600001,
        team_id=world.home,
        status="won",
        created_at=NOW - timedelta(hours=3),
        updated_at=NOW - timedelta(hours=2),
        settled_at=NOW - timedelta(minutes=1),
    )
    assert PickCountRateLimiter(world.session, per_hour=1).is_allowed(world.picker) is True

    support.add_pick(
        world.engine,
        user_id=world.picker,
        nba_game_id=22600002,
        team_id=world.home,
        status="lost",
        created_at=NOW - timedelta(hours=3),
        updated_at=NOW - timedelta(minutes=1),
        settled_at=NOW - timedelta(hours=2),
    )
    assert PickCountRateLimiter(world.session, per_hour=1).is_allowed(world.picker) is False


def test_another_users_rows_are_not_counted(world):
    _place(world, world.other, 300, NOW - timedelta(minutes=1))
    assert PickCountRateLimiter(world.session, per_hour=300).is_allowed(world.picker) is True
    assert PickCountRateLimiter(world.session, per_hour=300).is_allowed(world.other) is False


def test_the_count_is_one_statement_on_the_database_clock(world):
    statements: list[str] = []

    def _record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(world.clock, "before_cursor_execute", _record)
    try:
        PickCountRateLimiter(world.session, per_hour=300).is_allowed(world.picker)
    finally:
        event.remove(world.clock, "before_cursor_execute", _record)
    assert len(statements) == 1
    assert "now()" in statements[0].lower()
    assert "current_timestamp" not in statements[0].lower()


# ------------------------------------------------------------ the interface


def test_pick_rate_limiter_is_abstract():
    assert issubclass(PickRateLimiter, abc.ABC)
    assert "is_allowed" in PickRateLimiter.__abstractmethods__
    with pytest.raises(TypeError):
        PickRateLimiter()  # type: ignore[abstract]
    assert issubclass(PickCountRateLimiter, PickRateLimiter)


@pytest.mark.parametrize("verdict", [True, False])
def test_the_fake_returns_its_verdict(verdict):
    fake = FakePickRateLimiter(verdict)
    assert isinstance(fake, PickRateLimiter)
    assert fake.is_allowed(1) is verdict
    assert fake.is_allowed(2) is verdict


def test_get_pick_rate_limiter_wires_the_count_from_settings(world):
    settings = Settings(
        database_url="postgresql+psycopg://unused", _env_file=None, pick_rate_limit_per_hour=2
    )
    limiter = get_pick_rate_limiter(session=world.session, settings=settings)
    assert isinstance(limiter, PickCountRateLimiter)
    _place(world, world.picker, 1, NOW - timedelta(minutes=1))
    assert limiter.is_allowed(world.picker) is True
    _place(world, world.picker, 1, NOW - timedelta(minutes=1), first_game=500)
    assert limiter.is_allowed(world.picker) is False


# ----------------------------------------------------------------- settings


def test_settings_default_pick_rate_limit_is_300(monkeypatch):
    monkeypatch.delenv("PICK_RATE_LIMIT_PER_HOUR", raising=False)
    settings = Settings(database_url="postgresql+psycopg://unused", _env_file=None)
    assert settings.pick_rate_limit_per_hour == 300


def test_settings_reads_the_pick_rate_limit_from_env(monkeypatch):
    monkeypatch.setenv("PICK_RATE_LIMIT_PER_HOUR", "37")
    settings = Settings(database_url="postgresql+psycopg://unused", _env_file=None)
    assert settings.pick_rate_limit_per_hour == 37


@pytest.mark.parametrize("bad_value", ["0", "-1", "abc", "1.5"])
def test_settings_rejects_a_pick_rate_limit_that_is_not_a_positive_integer(monkeypatch, bad_value):
    monkeypatch.setenv("PICK_RATE_LIMIT_PER_HOUR", bad_value)
    with pytest.raises(ValidationError):
        Settings(database_url="postgresql+psycopg://unused", _env_file=None)

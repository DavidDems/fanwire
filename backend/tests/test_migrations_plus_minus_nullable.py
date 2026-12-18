"""EVENTS-025: the migration that makes player_game_stats.plus_minus nullable
(ADR 0058), the head when this unit landed (EVENTS-026 is on top of it now).

Upgrading to its revision drops NOT NULL and recreates the partial index
ix_player_game_stats_plus_minus_played with the predicate
`seconds_played IS NOT NULL AND plus_minus IS NOT NULL`; the model declares
the same. Downgrading to its parent raises
RuntimeError naming how many rows hold a NULL plus_minus and changes nothing;
with none it restores NOT NULL and the old, played-only index.

Each test starts from an empty public schema (as test_migrations_username_lower).
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.dialects import postgresql

from alembic import command
from app.db import make_engine, make_session_factory
from app.events.models import PlayerGameStats
from tests.events.players_support import add_game, add_line, add_player, add_team

_BACKEND_DIR = Path(__file__).resolve().parents[1]
# EVENTS-026 put the team_eras migration on top of this one, so it is no longer
# the head: this file drives it by name, as test_migrations_record_totals does.
_REVISION = "a1b7c3d9e5f2"
_PARENT_REVISION = "c5e9a2d7b814"
_INDEX = "ix_player_game_stats_plus_minus_played"
_PLAYED = "seconds_playedisnotnull"
_PLAYED_AND_RECORDED = "seconds_playedisnotnullandplus_minusisnotnull"


@pytest.fixture()
def alembic_config(postgres_url, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    engine = make_engine(postgres_url)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    engine.dispose()
    return Config(str(_BACKEND_DIR / "alembic.ini"))


@pytest.fixture()
def engine(postgres_url):
    engine = make_engine(postgres_url)
    yield engine
    engine.dispose()


def _squash(sql: str) -> str:
    return re.sub(r"[\s()]", "", sql).lower()


def _is_nullable(engine) -> bool:
    with engine.connect() as conn:
        value = conn.execute(
            text(
                "SELECT is_nullable FROM information_schema.columns "
                "WHERE table_name = 'player_game_stats' AND column_name = 'plus_minus'"
            )
        ).scalar_one()
    return value == "YES"


def _predicate(engine) -> str:
    with engine.connect() as conn:
        definition = conn.execute(
            text("SELECT indexdef FROM pg_indexes WHERE indexname = :name"), {"name": _INDEX}
        ).scalar_one()
    return _squash(definition.partition(" WHERE ")[2])


def _add_lines(engine, plus_minuses: list[int | None]) -> None:
    with make_session_factory(engine)() as session:
        home, away = add_team(session, "BOS"), add_team(session, "LAL")
        game = add_game(session, home=home, away=away, when=date(2003, 11, 1), season="2003-04")
        for n, value in enumerate(plus_minuses):
            player = add_player(session, "P", f"{n}")
            add_line(session, game=game, team=home, player=player, plus_minus=value)
        session.commit()


def test_upgrade_makes_the_column_nullable_and_rewrites_the_index_predicate(alembic_config, engine):
    command.upgrade(alembic_config, _REVISION)

    assert _is_nullable(engine)
    assert _predicate(engine) == _PLAYED_AND_RECORDED


def test_upgrade_changes_no_stored_value(alembic_config, engine):
    command.upgrade(alembic_config, _REVISION)
    command.downgrade(alembic_config, _PARENT_REVISION)
    _add_lines(engine, [5, -3, 0])

    command.upgrade(alembic_config, _REVISION)

    with engine.connect() as conn:
        stored = (
            conn.execute(text("SELECT plus_minus FROM player_game_stats ORDER BY id"))
            .scalars()
            .all()
        )
    assert stored == [5, -3, 0]


def test_the_model_declares_a_nullable_column_and_the_same_predicate():
    column = PlayerGameStats.__table__.c.plus_minus
    assert column.nullable is True
    (index,) = [i for i in PlayerGameStats.__table__.indexes if i.name == _INDEX]
    where = index.dialect_options["postgresql"]["where"]
    compiled = str(where.compile(dialect=postgresql.dialect()))
    assert _squash(compiled) == "player_game_stats.seconds_playedisnotnull" + (
        "andplayer_game_stats.plus_minusisnotnull"
    )


def test_downgrade_refuses_while_a_null_plus_minus_is_stored_and_names_the_count(
    alembic_config, engine
):
    command.upgrade(alembic_config, _REVISION)
    _add_lines(engine, [5, None, None])

    with pytest.raises(RuntimeError) as raised:
        command.downgrade(alembic_config, _PARENT_REVISION)

    assert "2" in str(raised.value)
    assert _is_nullable(engine)
    assert _predicate(engine) == _PLAYED_AND_RECORDED
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM player_game_stats")).scalar_one() == 3


def test_downgrade_with_no_nulls_restores_not_null_and_the_played_only_index(
    alembic_config, engine
):
    command.upgrade(alembic_config, _REVISION)
    assert _is_nullable(engine)
    _add_lines(engine, [5, -3])

    command.downgrade(alembic_config, _PARENT_REVISION)

    assert not _is_nullable(engine)
    assert _predicate(engine) == _PLAYED
    command.upgrade(alembic_config, _REVISION)
    assert _is_nullable(engine)
    assert _predicate(engine) == _PLAYED_AND_RECORDED

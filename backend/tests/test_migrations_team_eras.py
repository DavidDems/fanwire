"""EVENTS-026: the migration that creates `team_eras` and fills it from
`app.events.franchises.FRANCHISE_ERAS` for the teams already stored.

Its parent is the plus-minus migration
(a1b7c3d9e5f2), the head before this unit. Upgrading creates the table with
a bigint identity key, a foreign key to teams.id and a unique
(team_id, first_season); a team stored before the upgrade gets its eras, a
team with no era in FRANCHISE_ERAS gets none, and an empty `teams` gives an
empty table. Downgrading to the parent drops the table.

Each test starts from an empty public schema (as
test_migrations_plus_minus_nullable).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text

from alembic import command
from app.db import make_engine

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_PLUS_MINUS_REVISION = "a1b7c3d9e5f2"
SEATTLE = 1610612760
UNKNOWN = 1610612999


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


# This unit's revision; later migrations sit on top of it, so every upgrade
# below stops here rather than at "head".
_TEAM_ERAS_REVISION = "e3b9d5a7c1f4"


def _head_parent(config: Config) -> str:
    script = ScriptDirectory.from_config(config)
    parent = script.get_revision(_TEAM_ERAS_REVISION).down_revision
    assert isinstance(parent, str), f"{_TEAM_ERAS_REVISION} has parents {parent!r}"
    return parent


def _tables(engine) -> set[str]:
    return set(inspect(engine).get_table_names())


def _insert_team(engine, nba_team_id: int) -> int:
    with engine.begin() as conn:
        return conn.execute(
            text(
                "INSERT INTO teams (nba_team_id, name, abbreviation, conference, division) "
                "VALUES (:n, 'Stored', 'STO', 'Western', 'Northwest') RETURNING id"
            ),
            {"n": nba_team_id},
        ).scalar_one()


def _rows(engine, team_id: int) -> list[tuple]:
    with engine.connect() as conn:
        return sorted(
            tuple(row)
            for row in conn.execute(
                text(
                    "SELECT first_season, last_season, name, nickname, abbreviation, "
                    "conference, division FROM team_eras WHERE team_id = :t"
                ),
                {"t": team_id},
            )
        )


def _expected(nba_team_id: int) -> list[tuple]:
    from app.events.franchises import FRANCHISE_ERAS

    return sorted(
        (
            e.first_season,
            e.last_season,
            e.name,
            e.nickname,
            e.abbreviation,
            e.conference,
            e.division,
        )
        for e in FRANCHISE_ERAS
        if e.nba_team_id == nba_team_id
    )


def test_the_team_eras_migration_sits_on_top_of_the_plus_minus_one(alembic_config):
    assert _head_parent(alembic_config) == _PLUS_MINUS_REVISION


def test_upgrade_creates_the_table_with_its_key_and_unique_constraint(alembic_config, engine):
    command.upgrade(alembic_config, _TEAM_ERAS_REVISION)

    assert "team_eras" in _tables(engine)
    inspector = inspect(engine)
    columns = {c["name"]: c for c in inspector.get_columns("team_eras")}
    assert set(columns) == {
        "id",
        "team_id",
        "first_season",
        "last_season",
        "name",
        "nickname",
        "abbreviation",
        "conference",
        "division",
    }
    assert columns["last_season"]["nullable"] is True
    assert columns["id"]["type"].__class__.__name__ == "BIGINT"
    assert columns["id"].get("identity") is not None
    assert [
        (fk["constrained_columns"], fk["referred_table"])
        for fk in inspector.get_foreign_keys("team_eras")
    ] == [(["team_id"], "teams")]
    unique = [c["column_names"] for c in inspector.get_unique_constraints("team_eras")] + [
        i["column_names"] for i in inspector.get_indexes("team_eras") if i["unique"]
    ]
    assert ["team_id", "first_season"] in unique


def test_upgrade_fills_a_team_stored_before_it_from_the_franchise_eras(alembic_config, engine):
    command.upgrade(alembic_config, _head_parent(alembic_config))
    seattle = _insert_team(engine, SEATTLE)
    stranger = _insert_team(engine, UNKNOWN)

    command.upgrade(alembic_config, _TEAM_ERAS_REVISION)

    assert _rows(engine, seattle) == _expected(SEATTLE)
    assert len(_rows(engine, seattle)) >= 2
    assert _rows(engine, stranger) == []


def test_upgrade_with_no_teams_leaves_the_table_empty(alembic_config, engine):
    command.upgrade(alembic_config, _TEAM_ERAS_REVISION)

    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM team_eras")).scalar_one() == 0


def test_downgrade_to_the_parent_drops_the_table_and_upgrade_restores_and_refills_it(
    alembic_config, engine
):
    parent = _head_parent(alembic_config)
    command.upgrade(alembic_config, parent)
    seattle = _insert_team(engine, SEATTLE)
    command.upgrade(alembic_config, _TEAM_ERAS_REVISION)

    command.downgrade(alembic_config, parent)

    assert "team_eras" not in _tables(engine)
    assert "teams" in _tables(engine)
    command.upgrade(alembic_config, _TEAM_ERAS_REVISION)
    assert _rows(engine, seattle) == _expected(SEATTLE)

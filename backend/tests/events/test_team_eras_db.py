"""EVENTS-026: the `team_eras` table, `franchises.sync_team_eras` and
`service.team_eras` / `TeamEras.of`, against a real Postgres.

The schema comes from `Base.metadata.create_all`, so these tests need the
`TeamEra` model; every new name is imported inside the test body, so a
missing one fails that test, not the collection.

`sync_team_eras(session)` makes `team_eras` equal FRANCHISE_ERAS for the
teams already stored in `teams` (matched by nba_team_id): inserts what is
missing, updates what changed, deletes what FRANCHISE_ERAS lacks. A stored
team whose nba id has no era gets no rows. It is idempotent.

`TeamEras.of(team_id, season)` takes `teams.id` and returns a FranchiseEra.
A stored team with no era row covering the season falls back to its own
stored identity (name, abbreviation, conference, division).
"""

from __future__ import annotations

import pytest
from sqlalchemy import BigInteger, func, select
from sqlalchemy.exc import IntegrityError

from app.db import make_session_factory
from tests.clear_tables import clear_tables
from tests.events.players_support import make_players_engine, recorded_statements

SEATTLE = 1610612760
CHARLOTTE = 1610612766
UNKNOWN = 1610612999


@pytest.fixture()
def engine(postgres_url):
    engine = make_players_engine(postgres_url)
    yield engine
    clear_tables(engine)
    engine.dispose()


@pytest.fixture()
def session(engine):
    with make_session_factory(engine)() as session:
        yield session
        session.rollback()


def _team(session, nba_team_id: int, **overrides):
    from app.events.models import Team

    values = {
        "nba_team_id": nba_team_id,
        "name": f"Stored {nba_team_id}",
        "abbreviation": "STO",
        "conference": "Western",
        "division": "Northwest",
        **overrides,
    }
    team = Team(**values)
    session.add(team)
    session.flush()
    return team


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


def _rows(session, team_id: int) -> list[tuple]:
    from app.events.models import TeamEra

    return sorted(
        session.execute(
            select(
                TeamEra.first_season,
                TeamEra.last_season,
                TeamEra.name,
                TeamEra.nickname,
                TeamEra.abbreviation,
                TeamEra.conference,
                TeamEra.division,
            ).where(TeamEra.team_id == team_id)
        )
        .tuples()
        .all()
    )


def _count(session) -> int:
    from app.events.models import TeamEra

    return session.scalar(select(func.count()).select_from(TeamEra))


# ------------------------------------------------------------------ the table


def test_the_table_has_a_bigint_identity_key_and_the_listed_columns():
    from app.events.models import TeamEra

    table = TeamEra.__table__
    assert table.name == "team_eras"
    assert set(table.c.keys()) == {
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
    assert isinstance(table.c.id.type, BigInteger)
    assert table.c.id.identity is not None
    assert table.c.last_season.nullable is True
    assert [fk.target_fullname for fk in table.c.team_id.foreign_keys] == ["teams.id"]
    for name in ("team_id", "first_season", "name", "nickname", "abbreviation"):
        assert table.c[name].nullable is False, name


def test_team_and_first_season_are_unique(session):
    from app.events.models import TeamEra

    team = _team(session, SEATTLE)
    values = {
        "team_id": team.id,
        "first_season": "1985-86",
        "last_season": "1985-86",
        "name": "Seattle SuperSonics",
        "nickname": "SuperSonics",
        "abbreviation": "SEA",
        "conference": "Western",
        "division": "Pacific",
    }
    session.add(TeamEra(**values))
    session.flush()

    session.add(TeamEra(**{**values, "last_season": "1986-87"}))
    with pytest.raises(IntegrityError):
        session.flush()


# ------------------------------------------------------------- the sync


def test_sync_fills_a_stored_team_with_its_franchise_eras(session):
    team = _team(session, SEATTLE)
    from app.events.franchises import sync_team_eras

    sync_team_eras(session)
    session.flush()

    rows = _rows(session, team.id)
    assert rows == _expected(SEATTLE)
    assert len(rows) >= 2


def test_sync_gives_a_team_with_an_unknown_nba_id_no_rows_and_skips_absent_teams(session):
    stranger = _team(session, UNKNOWN)
    from app.events.franchises import sync_team_eras

    sync_team_eras(session)
    session.flush()

    assert _rows(session, stranger.id) == []
    assert _count(session) == 0  # only the stored team, and it has no eras


def test_sync_writes_rows_only_for_the_teams_stored(session):
    seattle = _team(session, SEATTLE)
    from app.events.franchises import sync_team_eras

    sync_team_eras(session)
    session.flush()

    assert _count(session) == len(_expected(SEATTLE))
    assert _rows(session, seattle.id) == _expected(SEATTLE)


def test_sync_is_idempotent_and_keeps_the_row_ids(session):
    from app.events.franchises import sync_team_eras
    from app.events.models import TeamEra

    _team(session, SEATTLE)
    sync_team_eras(session)
    session.flush()
    ids = sorted(session.scalars(select(TeamEra.id)).all())

    sync_team_eras(session)
    session.flush()

    assert sorted(session.scalars(select(TeamEra.id)).all()) == ids


def test_sync_updates_a_changed_row_in_place(session):
    from app.events.franchises import sync_team_eras
    from app.events.models import TeamEra

    team = _team(session, SEATTLE)
    sync_team_eras(session)
    session.flush()
    row = session.scalars(
        select(TeamEra).where(TeamEra.team_id == team.id, TeamEra.first_season == "1979-80")
    ).one()
    row_id = row.id
    row.name = "Wrong Name"
    row.division = "Atlantic"
    row.last_season = "1980-81"
    session.flush()

    sync_team_eras(session)
    session.flush()
    session.expire_all()

    assert _rows(session, team.id) == _expected(SEATTLE)
    assert session.get(TeamEra, row_id) is not None


def test_sync_deletes_rows_franchise_eras_does_not_have(session):
    from app.events.franchises import sync_team_eras
    from app.events.models import TeamEra

    team = _team(session, SEATTLE)
    stranger = _team(session, UNKNOWN)
    sync_team_eras(session)
    for owner, first in ((team, "1901-02"), (stranger, "1979-80")):
        session.add(
            TeamEra(
                team_id=owner.id,
                first_season=first,
                last_season=None,
                name="Ghosts",
                nickname="Ghosts",
                abbreviation="GHO",
                conference="Eastern",
                division="Central",
            )
        )
    session.flush()

    sync_team_eras(session)
    session.flush()
    session.expire_all()

    assert _rows(session, team.id) == _expected(SEATTLE)
    assert _rows(session, stranger.id) == []


def test_sync_inserts_a_row_that_was_deleted(session):
    from app.events.franchises import sync_team_eras
    from app.events.models import TeamEra

    team = _team(session, SEATTLE)
    sync_team_eras(session)
    session.flush()
    session.query(TeamEra).filter(TeamEra.team_id == team.id).delete()
    session.flush()
    assert _rows(session, team.id) == []

    sync_team_eras(session)
    session.flush()

    assert _rows(session, team.id) == _expected(SEATTLE)


# ---------------------------------------------------------- service reads


def _era_of(nba_team_id: int, season: str):
    from app.events.franchises import FRANCHISE_ERAS

    (era,) = [
        e
        for e in FRANCHISE_ERAS
        if e.nba_team_id == nba_team_id
        and int(e.first_season[:4]) <= int(season[:4])
        and (e.last_season is None or int(season[:4]) <= int(e.last_season[:4]))
    ]
    return era


@pytest.mark.parametrize(
    "season", ["1979-80", "1985-86", "2007-08", "2008-09", "2025-26", "2026-27"]
)
def test_of_returns_the_franchise_era_that_covers_the_season(session, season):
    from app.events import service
    from app.events.franchises import FranchiseEra, sync_team_eras

    team = _team(session, SEATTLE)
    sync_team_eras(session)
    session.commit()

    era = service.team_eras(session).of(team.id, season)

    assert isinstance(era, FranchiseEra)
    assert era == _era_of(SEATTLE, season)


def test_of_covers_each_era_s_first_and_last_season(session):
    from app.events import service
    from app.events.franchises import FRANCHISE_ERAS, sync_team_eras

    team = _team(session, SEATTLE)
    sync_team_eras(session)
    session.commit()
    eras = service.team_eras(session)

    for era in (e for e in FRANCHISE_ERAS if e.nba_team_id == SEATTLE):
        assert eras.of(team.id, era.first_season) == era
        if era.last_season is not None:
            assert eras.of(team.id, era.last_season) == era


def test_of_serves_every_stored_team_from_one_read(session):
    from app.events import service
    from app.events.franchises import sync_team_eras

    seattle = _team(session, SEATTLE)
    charlotte = _team(session, CHARLOTTE)
    sync_team_eras(session)
    session.commit()
    eras = service.team_eras(session)

    assert eras.of(seattle.id, "1985-86").name == "Seattle SuperSonics"
    assert eras.of(charlotte.id, "2004-05").name == "Charlotte Bobcats"
    assert eras.of(charlotte.id, "2025-26").name == "Charlotte Hornets"


def test_a_stored_team_with_no_era_covering_the_season_falls_back_to_its_own_identity(session):
    from app.events import service
    from app.events.franchises import sync_team_eras

    stranger = _team(session, UNKNOWN, name="Stored Stars", abbreviation="STA")
    charlotte = _team(
        session,
        CHARLOTTE,
        name="Charlotte Hornets",
        abbreviation="CHA",
        conference="Eastern",
        division="Southeast",
    )
    sync_team_eras(session)
    session.commit()
    eras = service.team_eras(session)

    for era in (eras.of(stranger.id, "1985-86"), eras.of(stranger.id, "2025-26")):
        assert (era.name, era.abbreviation, era.conference, era.division) == (
            "Stored Stars",
            "STA",
            "Western",
            "Northwest",
        )
    # Charlotte has no team in 2003-04: no era covers it, so today's identity.
    era = eras.of(charlotte.id, "2003-04")
    assert (era.name, era.abbreviation, era.conference, era.division) == (
        "Charlotte Hornets",
        "CHA",
        "Eastern",
        "Southeast",
    )


def test_building_the_eras_and_asking_them_costs_one_statement(engine, session):
    from app.events import service
    from app.events.franchises import sync_team_eras

    seattle = _team(session, SEATTLE)
    stranger = _team(session, UNKNOWN)
    sync_team_eras(session)
    session.commit()
    service.team_eras(session)  # warm the connection

    with recorded_statements(engine) as statements:
        eras = service.team_eras(session)
        eras.of(seattle.id, "1985-86")
        eras.of(seattle.id, "2025-26")
        eras.of(stranger.id, "1985-86")  # the fallback reads nothing more

    assert len(statements) == 1, statements
    assert "team_eras" in statements[0]

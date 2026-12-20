"""A small rated league for the /ratings route tests: rows written straight
into the three ratings tables (the refresh itself is `test_service.py`'s)."""

from __future__ import annotations

from decimal import Decimal

from app.ratings.routes import router
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.dependencies import get_session
from app.events.models import TeamEra
from app.ratings.models import PlayerRating, PlayerSeasonRating, TeamSeasonRating
from tests.events.players_support import add_player, add_team


def make_client(session_factory: sessionmaker[Session]) -> TestClient:
    app = FastAPI()
    app.include_router(router)

    def _override():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_session] = _override
    return TestClient(app)


def _d(value: float | None) -> Decimal | None:
    return None if value is None else Decimal(str(value))


def seed(session: Session, *, extra_players: int = 0) -> dict:
    """Seasons 1985-86, 2024-25 and 2025-26 (the latest). Team A was the
    Seattle SuperSonics to 2007-08 and the Oklahoma City Thunder after; team B
    never changed. Returns the ids by name."""
    a = add_team(session, "OKC", "Oklahoma City Thunder")
    b = add_team(session, "BOS", "Boston Celtics")
    session.add_all(
        [
            TeamEra(
                team_id=a.id,
                first_season="1979-80",
                last_season="2007-08",
                name="Seattle SuperSonics",
                nickname="SuperSonics",
                abbreviation="SEA",
                conference="West",
                division="Pacific",
            ),
            TeamEra(
                team_id=a.id,
                first_season="2008-09",
                last_season=None,
                name="Oklahoma City Thunder",
                nickname="Thunder",
                abbreviation="OKC",
                conference="West",
                division="Northwest",
            ),
        ]
    )
    ids: dict[str, int] = {"A": a.id, "B": b.id}

    def player(key, name, *, rating, provisional, seen, last, peak, peak_season, seasons):
        first, _, last_name = name.partition(" ")
        row = add_player(session, first, last_name)
        ids[key] = row.id
        if rating is not None:
            session.add(
                PlayerRating(
                    player_id=row.id,
                    rating=_d(rating),
                    provisional=provisional,
                    seconds_seen=seen,
                    last_nba_game_id=1,
                    last_season=last,
                    peak_rating=_d(peak),
                    peak_season=peak_season,
                )
            )
        for season, team, end, season_peak, seconds, season_provisional in seasons:
            session.add(
                PlayerSeasonRating(
                    player_id=row.id,
                    season=season,
                    team_id=ids[team],
                    end_rating=_d(end),
                    peak_rating=_d(season_peak),
                    seconds=seconds,
                    provisional=season_provisional,
                )
            )

    player("star", "Star One", rating=1750.40, provisional=False, seen=90_000, last="2025-26",
           peak=1790.60, peak_season="2024-25",
           seasons=[("2024-25", "A", 1770.20, 1790.60, 3000, False),
                    ("2025-26", "A", 1750.40, 1760.00, 2800, False)])  # fmt: skip
    player("mid", "Mid Two", rating=1600.60, provisional=False, seen=70_000, last="2025-26",
           peak=1620.00, peak_season="2024-25",
           seasons=[("2024-25", "B", 1580.00, 1620.00, 2500, False),
                    ("2025-26", "B", 1600.60, 1610.00, 2600, False)])  # fmt: skip
    player("rookie", "Rookie Three", rating=1650.00, provisional=True, seen=9_000, last="2025-26",
           peak=1655.00, peak_season="2025-26",
           seasons=[("2025-26", "B", 1650.00, 1655.00, 1500, True)])  # fmt: skip
    player("retired", "Retired Four", rating=1700.00, provisional=False, seen=80_000, last="1985-86",
           peak=1720.00, peak_season="1985-86",
           seasons=[("1985-86", "A", 1700.00, 1720.00, 2900, False)])  # fmt: skip
    player("burn", "Burnin Five", rating=1490.00, provisional=False, seen=40_000, last="1980-81",
           peak=None, peak_season=None, seasons=[])  # fmt: skip
    player("unrated", "Nobody Six", rating=None, provisional=False, seen=0, last="",
           peak=None, peak_season=None, seasons=[])  # fmt: skip
    for n in range(extra_players):
        player(f"extra{n}", f"Extra P{n}", rating=1400.0 + n, provisional=False, seen=50_000,
               last="2025-26", peak=1450.0 + n, peak_season="2025-26",
               seasons=[("2025-26", "B", 1400.0 + n, 1450.0 + n, 2000, False)])  # fmt: skip
    for team, season, rating, games in (
        ("A", "2025-26", 1560.20, 82),
        ("B", "2025-26", 1480.90, 82),
        ("A", "1985-86", 1510.00, 82),
    ):
        session.add(
            TeamSeasonRating(team_id=ids[team], season=season, rating=_d(rating), games=games)
        )
    session.commit()
    return ids

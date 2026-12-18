"""Shared builders for EVENTS-026's franchise-era tests (test_eras_api.py,
test_eras_statements.py) and the one constant the existing statement-count
tests share.

`build_world` writes a small history straight into the database, with real
nba.com team ids, so the loader's floor (2003-04) does not matter:

- Seattle, stored as today's identity (1610612760: "Oklahoma City Thunder",
  OKC, Western/Northwest), the Lakers, the Celtics and the Rockets;
- 1985-86 and/or 2025-26, each: four regular games that Seattle wins (plus,
  with `finals`, a four-game NBA Finals that Seattle sweeps from the Lakers);
- P1 (Seattle in both seasons), P3 (Seattle in 1985-86 only), P4 (the Lakers
  in both). Every counting line is a played 10 minutes of zeros except the
  points set below.

The builder calls `sync_team_eras`, which is the code under test, inside
the test body (never at import) so a missing module fails the test, not the
collection.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.events.models import Game, Player, Team
from tests.events.players_support import add_game, add_line, add_player
from tests.events.records_support import rebuild_totals

# EVENTS-026: + the eras read. Every endpoint that names a team by its
# season's era may issue this many more statements than it did before.
ERAS_READ = 1

OLD = "1985-86"
NEW = "2025-26"

SEA_NBA = 1610612760
LAL_NBA = 1610612747
BOS_NBA = 1610612738
HOU_NBA = 1610612745

# What `teams` stores: today's identity.
TODAY = {
    SEA_NBA: ("Oklahoma City Thunder", "OKC", "Western", "Northwest"),
    LAL_NBA: ("Los Angeles Lakers", "LAL", "Western", "Pacific"),
    BOS_NBA: ("Boston Celtics", "BOS", "Eastern", "Atlantic"),
    HOU_NBA: ("Houston Rockets", "HOU", "Western", "Southwest"),
}

# What a response names Seattle in each season.
SEATTLE = {OLD: ("Seattle SuperSonics", "SEA"), NEW: ("Oklahoma City Thunder", "OKC")}

_START = {OLD: date(1985, 11, 1), NEW: date(2025, 11, 1)}
# Seattle's top game by team points and by player points, per season.
_TEAM_POINTS = {OLD: 140, NEW: 130}
_P3_POINTS = 60  # 1985-86 only: the player-points record
_P1_BIG_POINTS = 50  # 2025-26 only: the runner-up in the player-points record
_P4_BIG_POINTS = 40  # 1985-86, in a loss at home to Seattle: the third


@dataclass
class World:
    teams: dict[int, int] = field(default_factory=dict)  # nba team id -> teams.id
    players: dict[str, int] = field(default_factory=dict)  # "P1" -> players.id
    games: dict[tuple[str, str], int] = field(default_factory=dict)  # (season, "g1") -> id
    seasons: tuple[str, ...] = ()

    @property
    def sea(self) -> int:
        return self.teams[SEA_NBA]


def _team(session: Session, nba_team_id: int) -> Team:
    name, abbreviation, conference, division = TODAY[nba_team_id]
    team = Team(
        nba_team_id=nba_team_id,
        name=name,
        abbreviation=abbreviation,
        conference=conference,
        division=division,
    )
    session.add(team)
    session.flush()
    return team


def build_world(
    session_factory: sessionmaker[Session],
    seasons: tuple[str, ...] = (OLD, NEW),
    *,
    finals: bool = False,
    sync: bool = True,
) -> World:
    """Write the world and (unless `sync` is False) run sync_team_eras."""
    world = World(seasons=seasons)
    with session_factory() as session:
        teams = {nba_id: _team(session, nba_id) for nba_id in TODAY}
        sea, lal, bos, hou = (teams[n] for n in (SEA_NBA, LAL_NBA, BOS_NBA, HOU_NBA))
        world.teams = {nba_id: team.id for nba_id, team in teams.items()}
        p1 = add_player(session, "Pat", "One")
        p3 = add_player(session, "Pat", "Three")
        p4 = add_player(session, "Pat", "Four")
        world.players = {"P1": p1.id, "P3": p3.id, "P4": p4.id}

        for season in seasons:
            _season(session, world, season, sea, lal, bos, hou, (p1, p3, p4), finals)
        rebuild_totals(session)
        session.commit()
        if sync:
            from app.events.franchises import sync_team_eras

            sync_team_eras(session)
            session.commit()
    return world


def _season(
    session: Session,
    world: World,
    season: str,
    sea: Team,
    lal: Team,
    bos: Team,
    hou: Team,
    players: tuple[Player, Player, Player],
    finals: bool,
) -> None:
    p1, p3, p4 = players
    day = datetime.combine(_START[season], time(19, 30))

    def when() -> datetime:
        nonlocal day
        current, day = day, day + timedelta(days=1)
        return current

    def game(key: str, home: Team, away: Team, home_score: int, away_score: int, **kw: Any) -> Game:
        row = add_game(
            session,
            home=home,
            away=away,
            when=when(),
            season=season,
            home_score=home_score,
            away_score=away_score,
            **kw,
        )
        world.games[(season, key)] = row.id
        return row

    seattle_players = [p1] + ([p3] if season == OLD else [])
    top = _TEAM_POINTS[season]

    def play(row: Game, sea_points: dict[int, int], lal_points: dict[int, int] | None = None):
        for player in seattle_players:
            add_line(
                session,
                game=row,
                team=sea,
                player=player,
                points=sea_points.get(player.id, 25 if player is p3 else 20),
            )
        if row.home_team_id == lal.id or row.away_team_id == lal.id:
            add_line(
                session,
                game=row,
                team=lal,
                player=p4,
                points=(lal_points or {}).get(p4.id, 30),
            )

    # Seattle wins all four regular games.
    g1 = game("g1", sea, lal, top, 100)
    big = {p3.id: _P3_POINTS} if season == OLD else {p1.id: _P1_BIG_POINTS}
    play(g1, big)
    g2 = game("g2", lal, sea, 95, 105)
    play(g2, {}, {p4.id: _P4_BIG_POINTS if season == OLD else 35})
    play(game("g3", sea, bos, 110, 100), {})
    play(game("g4", hou, sea, 90, 100), {})
    if finals:
        for n in range(4):
            play(
                game(f"f{n + 1}", sea, lal, 100, 90, game_type="playoffs", label="NBA Finals"),
                {},
            )


def refs(body: Any) -> set[tuple[str, str]]:
    """Every (name, abbreviation) object nested anywhere in a response."""
    found: set[tuple[str, str]] = set()

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            if "name" in value and "abbreviation" in value:
                found.add((value["name"], value["abbreviation"]))
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(body)
    return found


def stored_team(session: Session, nba_team_id: int) -> Team:
    return session.scalars(select(Team).where(Team.nba_team_id == nba_team_id)).one()

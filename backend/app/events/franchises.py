"""Franchise eras (EVENTS-026, ADR 0058 item 6): each franchise's name,
abbreviation, conference and division by season from 1979-80, as league
reference data kept in code and synced to the `team_eras` table.

`dataset.TEAMS` stays today's identity; the open era of every franchise is
derived from its TEAMS row (never retyped), and the earlier eras are the
tables below. An era is a run of seasons in which name, abbreviation,
conference and division were all the same, so a franchise's eras are the
intersection of its name history and its division history.

Sources, per franchise, in the comments below: nba.com team histories and
Basketball-Reference's season pages (https://www.basketball-reference.com/
leagues/NBA_<end year>.html, e.g. NBA_1989.html is 1988-89), whose standings
tables give each season's conferences and divisions. The loader checks every
game's team nicknames against these eras (app.events.nba_history), so a wrong
boundary season fails the load with the game named.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.events.dataset import TEAMS, season_label
from app.events.models import Team, TeamEra

_EAST = "Eastern"
_WEST = "Western"
_FIRST = 1979  # the first season covered: 1979-80
# The last season of the pre-2004 divisions (2003-04): 2004-05 onward is
# today's six divisions for every franchise.
_LAST_OLD = 2003


@dataclass(frozen=True)
class FranchiseEra:
    """One franchise identity over a run of seasons. `last_season` is None
    for the current era. `nickname` is the dataset's hometeamName/
    awayteamName spelling; `name` the full display name."""

    nba_team_id: int
    first_season: str
    last_season: str | None
    name: str
    nickname: str
    abbreviation: str
    conference: str
    division: str

    def covers(self, season: str) -> bool:
        """Whether `season` ("YYYY-YY" labels order as the seasons do) is in
        this era."""
        return self.first_season <= season and (
            self.last_season is None or season <= self.last_season
        )


@dataclass(frozen=True)
class _Name:
    """A name run, by start year. `name` and `abbreviation` None: today's
    (the franchise's TEAMS row); only the open run may say so."""

    first: int
    last: int | None
    nickname: str
    name: str | None = None
    abbreviation: str | None = None


@dataclass(frozen=True)
class _Place:
    """A conference/division run, by start year. `conference` and
    `division` None: today's (the franchise's TEAMS row)."""

    first: int
    last: int | None
    conference: str | None = None
    division: str | None = None


def _name(first: int, last: int, name: str, nickname: str, abbreviation: str) -> _Name:
    return _Name(first, last, nickname, name, abbreviation)


def _today_name(first: int, nickname: str) -> _Name:
    return _Name(first, None, nickname)


def _place(first: int, last: int, conference: str, division: str) -> _Place:
    return _Place(first, last, conference, division)


def _today_place(first: int) -> _Place:
    return _Place(first, None)


def _eras(
    nba_team_id: int, names: tuple[_Name, ...], places: tuple[_Place, ...]
) -> list[FranchiseEra]:
    today = TEAMS[nba_team_id]
    eras: list[FranchiseEra] = []
    for n in names:
        for p in places:
            first = max(n.first, p.first)
            ends = [end for end in (n.last, p.last) if end is not None]
            last = min(ends) if ends else None
            if last is not None and first > last:
                continue
            eras.append(
                FranchiseEra(
                    nba_team_id=nba_team_id,
                    first_season=season_label(first),
                    last_season=None if last is None else season_label(last),
                    name=n.name or today.name,
                    nickname=n.nickname,
                    abbreviation=n.abbreviation or today.abbreviation,
                    conference=p.conference or today.conference,
                    division=p.division or today.division,
                )
            )
    return sorted(eras, key=lambda e: e.first_season)


# nba.com ids, in dataset.TEAMS order. Every franchise ends with
# _today_place(2004): the six divisions of 2004-05 are today's.
_HISTORY: dict[int, tuple[tuple[_Name, ...], tuple[_Place, ...]]] = {
    # Boston Celtics: one identity; Atlantic throughout.
    1610612738: ((_today_name(_FIRST, "Celtics"),), (_today_place(_FIRST),)),
    # Brooklyn Nets: New Jersey Nets (NJN) to 2011-12, Brooklyn (BKN) from
    # 2012-13 (nba.com/nets history); Atlantic throughout.
    1610612751: (
        (
            _name(_FIRST, 2011, "New Jersey Nets", "Nets", "NJN"),
            _today_name(2012, "Nets"),
        ),
        (_today_place(_FIRST),),
    ),
    # New York Knicks: one identity; Atlantic throughout.
    1610612752: ((_today_name(_FIRST, "Knicks"),), (_today_place(_FIRST),)),
    # Philadelphia 76ers: one identity; Atlantic throughout.
    1610612755: ((_today_name(_FIRST, "76ers"),), (_today_place(_FIRST),)),
    # Toronto Raptors: expansion 1995-96, Central until the 2004-05 move to
    # the Atlantic (B-R NBA_1996, NBA_2002, NBA_2004, NBA_2005).
    1610612761: (
        (_today_name(1995, "Raptors"),),
        (_place(1995, _LAST_OLD, _EAST, "Central"), _today_place(2004)),
    ),
    # Chicago Bulls: Western Midwest in 1979-80, Eastern Central from 1980-81
    # (B-R NBA_1980, NBA_1981).
    1610612741: (
        (_today_name(_FIRST, "Bulls"),),
        (_place(_FIRST, _FIRST, _WEST, "Midwest"), _today_place(1980)),
    ),
    # Cleveland Cavaliers: one identity; Central throughout.
    1610612739: ((_today_name(_FIRST, "Cavaliers"),), (_today_place(_FIRST),)),
    # Detroit Pistons: one identity; Central throughout.
    1610612765: ((_today_name(_FIRST, "Pistons"),), (_today_place(_FIRST),)),
    # Indiana Pacers: one identity; Central throughout.
    1610612754: ((_today_name(_FIRST, "Pacers"),), (_today_place(_FIRST),)),
    # Milwaukee Bucks: Western Midwest in 1979-80, Eastern Central from
    # 1980-81 (B-R NBA_1980, NBA_1981).
    1610612749: (
        (_today_name(_FIRST, "Bucks"),),
        (_place(_FIRST, _FIRST, _WEST, "Midwest"), _today_place(1980)),
    ),
    # Atlanta Hawks: one identity; Eastern Central until 2003-04, Southeast
    # from 2004-05.
    1610612737: (
        (_today_name(_FIRST, "Hawks"),),
        (_place(_FIRST, _LAST_OLD, _EAST, "Central"), _today_place(2004)),
    ),
    # Charlotte (nba.com gives the 1988-2002 Hornets' history to this id):
    # Hornets (CHH) 1988-89 to 2001-02, no team 2002-03 and 2003-04,
    # Bobcats (CHA) 2004-05 to 2013-14, Hornets (CHA) from 2014-15. Divisions
    # (B-R NBA_1989 to NBA_2002): 1988-89 Eastern Atlantic, 1989-90 Western
    # Midwest, 1990-91 to 2001-02 Eastern Central, then Southeast.
    1610612766: (
        (
            _name(1988, 2001, "Charlotte Hornets", "Hornets", "CHH"),
            _name(2004, 2013, "Charlotte Bobcats", "Bobcats", "CHA"),
            _today_name(2014, "Hornets"),
        ),
        (
            _place(1988, 1988, _EAST, "Atlantic"),
            _place(1989, 1989, _WEST, "Midwest"),
            _place(1990, 2001, _EAST, "Central"),
            _today_place(2004),
        ),
    ),
    # Miami Heat: expansion 1988-89 in the Western Midwest, Eastern Atlantic
    # 1989-90 to 2003-04 (B-R NBA_1989, NBA_1990), Southeast from 2004-05.
    1610612748: (
        (_today_name(1988, "Heat"),),
        (
            _place(1988, 1988, _WEST, "Midwest"),
            _place(1989, _LAST_OLD, _EAST, "Atlantic"),
            _today_place(2004),
        ),
    ),
    # Orlando Magic: expansion 1989-90 in the Eastern Central, 1990-91
    # Western Midwest, Eastern Atlantic 1991-92 to 2003-04 (B-R NBA_1990,
    # NBA_1991, NBA_1992), Southeast from 2004-05.
    1610612753: (
        (_today_name(1989, "Magic"),),
        (
            _place(1989, 1989, _EAST, "Central"),
            _place(1990, 1990, _WEST, "Midwest"),
            _place(1991, _LAST_OLD, _EAST, "Atlantic"),
            _today_place(2004),
        ),
    ),
    # Washington: Bullets (WSB) to 1996-97, Wizards (WAS) from 1997-98
    # (nba.com/wizards history); Atlantic to 2003-04 (B-R NBA_1980 to
    # NBA_2004), Southeast from 2004-05.
    1610612764: (
        (
            _name(_FIRST, 1996, "Washington Bullets", "Bullets", "WSB"),
            _today_name(1997, "Wizards"),
        ),
        (_place(_FIRST, _LAST_OLD, _EAST, "Atlantic"), _today_place(2004)),
    ),
    # Denver Nuggets: one identity; Western Midwest until 2003-04, Northwest
    # from 2004-05.
    1610612743: (
        (_today_name(_FIRST, "Nuggets"),),
        (_place(_FIRST, _LAST_OLD, _WEST, "Midwest"), _today_place(2004)),
    ),
    # Minnesota Timberwolves: expansion 1989-90; Western Midwest until
    # 2003-04, Northwest from 2004-05.
    1610612750: (
        (_today_name(1989, "Timberwolves"),),
        (_place(1989, _LAST_OLD, _WEST, "Midwest"), _today_place(2004)),
    ),
    # Oklahoma City / Seattle: SuperSonics (SEA) to 2007-08, Thunder (OKC)
    # from 2008-09 (nba.com/thunder history); Pacific to 2003-04, Northwest
    # from 2004-05.
    1610612760: (
        (
            _name(_FIRST, 2007, "Seattle SuperSonics", "SuperSonics", "SEA"),
            _today_name(2008, "Thunder"),
        ),
        (_place(_FIRST, _LAST_OLD, _WEST, "Pacific"), _today_place(2004)),
    ),
    # Portland Trail Blazers: one identity; Pacific until 2003-04, Northwest
    # from 2004-05.
    1610612757: (
        (_today_name(_FIRST, "Trail Blazers"),),
        (_place(_FIRST, _LAST_OLD, _WEST, "Pacific"), _today_place(2004)),
    ),
    # Utah Jazz: in Utah from 1979-80; Midwest until 2003-04, Northwest from
    # 2004-05.
    1610612762: (
        (_today_name(_FIRST, "Jazz"),),
        (_place(_FIRST, _LAST_OLD, _WEST, "Midwest"), _today_place(2004)),
    ),
    # Golden State Warriors: one identity; Pacific throughout.
    1610612744: ((_today_name(_FIRST, "Warriors"),), (_today_place(_FIRST),)),
    # Clippers: San Diego (SDC) to 1983-84, Los Angeles (LAC) from 1984-85
    # (nba.com/clippers history); Pacific throughout.
    1610612746: (
        (
            _name(_FIRST, 1983, "San Diego Clippers", "Clippers", "SDC"),
            _today_name(1984, "Clippers"),
        ),
        (_today_place(_FIRST),),
    ),
    # Los Angeles Lakers: one identity; Pacific throughout.
    1610612747: ((_today_name(_FIRST, "Lakers"),), (_today_place(_FIRST),)),
    # Phoenix Suns: one identity; Pacific throughout.
    1610612756: ((_today_name(_FIRST, "Suns"),), (_today_place(_FIRST),)),
    # Kings: Kansas City (KCK) to 1984-85, Sacramento (SAC) from 1985-86
    # (nba.com/kings history); Midwest to 1987-88 (B-R NBA_1988), Pacific
    # from 1988-89 (B-R NBA_1989).
    1610612758: (
        (
            _name(_FIRST, 1984, "Kansas City Kings", "Kings", "KCK"),
            _today_name(1985, "Kings"),
        ),
        (_place(_FIRST, 1987, _WEST, "Midwest"), _today_place(1988)),
    ),
    # Dallas Mavericks: expansion 1980-81; Midwest until 2003-04, Southwest
    # from 2004-05.
    1610612742: (
        (_today_name(1980, "Mavericks"),),
        (_place(1980, _LAST_OLD, _WEST, "Midwest"), _today_place(2004)),
    ),
    # Houston Rockets: Eastern Central in 1979-80, Western Midwest 1980-81
    # to 2003-04 (B-R NBA_1980, NBA_1981), Southwest from 2004-05.
    1610612745: (
        (_today_name(_FIRST, "Rockets"),),
        (
            _place(_FIRST, _FIRST, _EAST, "Central"),
            _place(1980, _LAST_OLD, _WEST, "Midwest"),
            _today_place(2004),
        ),
    ),
    # Vancouver / Memphis Grizzlies: Vancouver (VAN) 1995-96 to 2000-01,
    # Memphis (MEM) from 2001-02 (nba.com/grizzlies history); Midwest to
    # 2003-04, Southwest from 2004-05.
    1610612763: (
        (
            _name(1995, 2000, "Vancouver Grizzlies", "Grizzlies", "VAN"),
            _today_name(2001, "Grizzlies"),
        ),
        (_place(1995, _LAST_OLD, _WEST, "Midwest"), _today_place(2004)),
    ),
    # New Orleans (nba.com/pelicans history): expansion identity from
    # 2002-03: Hornets (NOH) 2002-03 to 2004-05, Oklahoma City Hornets (NOK)
    # 2005-06 and 2006-07, Hornets (NOH) 2007-08 to 2012-13, Pelicans (NOP)
    # from 2013-14. Eastern Central in 2002-03 and 2003-04 (B-R NBA_2003,
    # NBA_2004), Southwest from 2004-05.
    1610612740: (
        (
            _name(2002, 2004, "New Orleans Hornets", "Hornets", "NOH"),
            _name(2005, 2006, "Oklahoma City Hornets", "Hornets", "NOK"),
            _name(2007, 2012, "New Orleans Hornets", "Hornets", "NOH"),
            _today_name(2013, "Pelicans"),
        ),
        (_place(2002, _LAST_OLD, _EAST, "Central"), _today_place(2004)),
    ),
    # San Antonio Spurs: Eastern Central in 1979-80, Western Midwest 1980-81
    # to 2003-04 (B-R NBA_1980, NBA_1981), Southwest from 2004-05.
    1610612759: (
        (_today_name(_FIRST, "Spurs"),),
        (
            _place(_FIRST, _FIRST, _EAST, "Central"),
            _place(1980, _LAST_OLD, _WEST, "Midwest"),
            _today_place(2004),
        ),
    ),
}

FRANCHISE_ERAS: tuple[FranchiseEra, ...] = tuple(
    era for nba_team_id in TEAMS for era in _eras(nba_team_id, *_HISTORY[nba_team_id])
)


def era_of(nba_team_id: int, season: str) -> FranchiseEra | None:
    """The era of a franchise in a season ("YYYY-YY" labels order as the
    seasons do), or None when it had no team then (Charlotte, 2002-04)."""
    return next(
        (era for era in FRANCHISE_ERAS if era.nba_team_id == nba_team_id and era.covers(season)),
        None,
    )


def sync_team_eras(session: Session) -> None:
    """Make `team_eras` equal FRANCHISE_ERAS for the teams already stored
    (matched by nba_team_id): insert what is missing, update what changed in
    place (row ids stay), delete what FRANCHISE_ERAS lacks, including every
    row of a team with no era. Idempotent; flushes, never commits."""
    stored = {team.nba_team_id: team.id for team in session.scalars(select(Team))}
    wanted = {
        (stored[era.nba_team_id], era.first_season): era
        for era in FRANCHISE_ERAS
        if era.nba_team_id in stored
    }
    existing = {(row.team_id, row.first_season): row for row in session.scalars(select(TeamEra))}

    gone = [row.id for key, row in existing.items() if key not in wanted]
    if gone:
        session.execute(delete(TeamEra).where(TeamEra.id.in_(gone)))
    for key, era in wanted.items():
        row = existing.get(key)
        if row is None:
            row = TeamEra(team_id=key[0], first_season=era.first_season)
            session.add(row)
        row.last_season = era.last_season
        row.name = era.name
        row.nickname = era.nickname
        row.abbreviation = era.abbreviation
        row.conference = era.conference
        row.division = era.division
    session.flush()

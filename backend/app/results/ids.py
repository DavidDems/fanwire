"""balldontlie ids to nba.com ids (EVENTS-018).

balldontlie has its own game and team ids and no nba.com id, while every
stored row is keyed by nba.com ids. A team maps through TEAM_TABLE (keyed on
balldontlie's id, checked by the abbreviation the API sends); a game maps
through the season's LeagueSchedule file, on its US Eastern tip-off date plus
home and away team, never the API's `date` field. A game that does not map is
an UnmatchedGame for the caller to report: it never yields a row.

The file is read with app.events.dataset's rules, as app.events.schedule
reads it (0 or blank team is undecided, a 00:00:00 start is a time not set,
the id's prefix decides the type and its digits the season), but not through
app.events.schedule, which imports the models. Pure: no network, no AWS, no
file written.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

from app.events.dataset import (
    ALL_STAR,
    PRESEASON,
    STORED_GAME_TYPES,
    DatasetError,
    game_datetime,
    optional_int,
    read_rows,
    season_label,
    season_of,
    whole_number,
)

_EASTERN = ZoneInfo("America/New_York")
_TIME_TBD = time(0, 0)


@dataclass(frozen=True)
class BdlTeam:
    bdl_id: int
    abbreviation: str
    nba_team_id: int


# balldontlie's 30 current teams as its documented `GET /nba/v1/teams` lists
# them (ids 1-30, alphabetical by full name), each with its nba.com team id
# from app.events.dataset.TEAMS. The bdl ids come from the docs; EVENTS-019's
# first real call confirms them. Tests check this table against TEAMS.
TEAM_TABLE: tuple[BdlTeam, ...] = (
    BdlTeam(1, "ATL", 1610612737),
    BdlTeam(2, "BOS", 1610612738),
    BdlTeam(3, "BKN", 1610612751),
    BdlTeam(4, "CHA", 1610612766),
    BdlTeam(5, "CHI", 1610612741),
    BdlTeam(6, "CLE", 1610612739),
    BdlTeam(7, "DAL", 1610612742),
    BdlTeam(8, "DEN", 1610612743),
    BdlTeam(9, "DET", 1610612765),
    BdlTeam(10, "GSW", 1610612744),
    BdlTeam(11, "HOU", 1610612745),
    BdlTeam(12, "IND", 1610612754),
    BdlTeam(13, "LAC", 1610612746),
    BdlTeam(14, "LAL", 1610612747),
    BdlTeam(15, "MEM", 1610612763),
    BdlTeam(16, "MIA", 1610612748),
    BdlTeam(17, "MIL", 1610612749),
    BdlTeam(18, "MIN", 1610612750),
    BdlTeam(19, "NOP", 1610612740),
    BdlTeam(20, "NYK", 1610612752),
    BdlTeam(21, "OKC", 1610612760),
    BdlTeam(22, "ORL", 1610612753),
    BdlTeam(23, "PHI", 1610612755),
    BdlTeam(24, "PHX", 1610612756),
    BdlTeam(25, "POR", 1610612757),
    BdlTeam(26, "SAC", 1610612758),
    BdlTeam(27, "SAS", 1610612759),
    BdlTeam(28, "TOR", 1610612761),
    BdlTeam(29, "UTA", 1610612762),
    BdlTeam(30, "WAS", 1610612764),
)
_BY_BDL_ID = {team.bdl_id: team for team in TEAM_TABLE}


class UnmatchedGame(Exception):
    """A balldontlie game that maps to no single nba.com game: the caller
    reports it and writes nothing for it."""


class UnknownTeam(UnmatchedGame):
    """A balldontlie team id not in TEAM_TABLE, or sent with another
    abbreviation than the table's."""


class NoScheduleRow(UnmatchedGame):
    """No schedule row on that ET date with that home and away team."""


class AmbiguousScheduleRows(UnmatchedGame):
    """Two or more schedule rows on that ET date with that home and away team."""


def nba_team_id(bdl_id: int, abbreviation: str) -> int:
    team = _BY_BDL_ID.get(bdl_id)
    if team is None or team.abbreviation != abbreviation:
        raise UnknownTeam(
            f"balldontlie team {bdl_id} ({abbreviation!r}) is not one of the table's 30 teams"
        )
    return team.nba_team_id


SCHEDULE_READ_COLUMNS = (
    "gameId",
    "gameDateTimeEst",
    "homeTeamId",
    "awayTeamId",
    "homeTeamCity",
    "homeTeamName",
    "awayTeamCity",
    "awayTeamName",
    "arenaName",
    "arenaCity",
    "arenaState",
    "gameLabel",
    "gameSubLabel",
    "seriesGameNumber",
)


@dataclass(frozen=True)
class ScheduleRow:
    """One stored-type schedule row. `tip_off` is naive US Eastern, as
    written; the copy fields are the file's exact text ('' when blank), for
    EVENTS-019's writer to copy byte for byte."""

    nba_game_id: int
    tip_off: datetime
    time_tbd: bool
    home_nba_team_id: int | None
    away_nba_team_id: int | None
    home_team_city: str
    home_team_name: str
    away_team_city: str
    away_team_name: str
    arena_name: str
    arena_city: str
    arena_state: str
    game_label: str
    game_sub_label: str
    series_game_number: str


class ScheduleIndex:
    """A season's schedule rows by ET tip-off date."""

    def __init__(self, rows: list[ScheduleRow]) -> None:
        by_date: defaultdict[date, list[ScheduleRow]] = defaultdict(list)
        for row in rows:
            by_date[row.tip_off.date()].append(row)
        self._by_date = {
            day: tuple(sorted(day_rows, key=lambda r: (r.tip_off, r.nba_game_id)))
            for day, day_rows in by_date.items()
        }

    def on_date(self, day: date) -> list[ScheduleRow]:
        """That ET date's rows by tip-off then id, undecided teams included."""
        return list(self._by_date.get(day, ()))

    def match(self, day: date, home_nba_team_id: int, away_nba_team_id: int) -> ScheduleRow:
        """The one row on that ET date with those teams; an undecided team
        (None) never equals a team id, so its row never matches."""
        candidates = sorted(
            (
                row
                for row in self._by_date.get(day, ())
                if row.home_nba_team_id == home_nba_team_id
                and row.away_nba_team_id == away_nba_team_id
            ),
            key=lambda r: r.nba_game_id,
        )
        what = f"{day.isoformat()}, home {home_nba_team_id}, away {away_nba_team_id}"
        if not candidates:
            raise NoScheduleRow(f"no schedule row on {what}")
        if len(candidates) > 1:
            game_ids = ", ".join(str(row.nba_game_id) for row in candidates)
            raise AmbiguousScheduleRows(f"{len(candidates)} schedule rows on {what}: {game_ids}")
        return candidates[0]


def read_schedule(path: Path, season: str) -> ScheduleIndex:
    """The file's stored-type rows (preseason and All-Star dropped). A
    missing column, a row of another season, an unknown game type or two
    rows of one game that disagree is a DatasetError."""
    rows: dict[int, ScheduleRow] = {}
    try:
        for raw in read_rows(path, SCHEDULE_READ_COLUMNS):
            row = _parse_row(raw, season)
            prefix = str(row.nba_game_id)[0]
            if prefix in (PRESEASON, ALL_STAR):
                continue
            if prefix not in STORED_GAME_TYPES:
                raise DatasetError(
                    f"game {row.nba_game_id}: unknown game id type prefix {prefix!r}"
                )
            first = rows.setdefault(row.nba_game_id, row)
            if first != row:
                raise DatasetError(f"conflicting rows for game {row.nba_game_id}: {first} vs {row}")
    except DatasetError as exc:
        if str(exc).startswith(path.name):
            raise
        raise DatasetError(f"{path.name}: {exc}") from exc
    return ScheduleIndex(list(rows.values()))


def _parse_row(raw: dict[str, str], season: str) -> ScheduleRow:
    nba_game_id = whole_number(raw["gameId"], "gameId")
    row_season = season_label(season_of(nba_game_id))
    if row_season != season:
        raise DatasetError(f"game {nba_game_id} is a {row_season} game, not {season}")
    tip_off = game_datetime(raw["gameDateTimeEst"], nba_game_id)
    what = f"game {nba_game_id}"
    return ScheduleRow(
        nba_game_id=nba_game_id,
        tip_off=tip_off,
        time_tbd=tip_off.time() == _TIME_TBD,
        home_nba_team_id=_team(raw["homeTeamId"], f"{what} homeTeamId"),
        away_nba_team_id=_team(raw["awayTeamId"], f"{what} awayTeamId"),
        home_team_city=raw["homeTeamCity"],
        home_team_name=raw["homeTeamName"],
        away_team_city=raw["awayTeamCity"],
        away_team_name=raw["awayTeamName"],
        arena_name=raw["arenaName"],
        arena_city=raw["arenaCity"],
        arena_state=raw["arenaState"],
        game_label=raw["gameLabel"],
        game_sub_label=raw["gameSubLabel"],
        series_game_number=raw["seriesGameNumber"],
    )


def _team(value: str, what: str) -> int | None:
    """An nba.com team id; 0 or blank is a team not decided yet."""
    return optional_int(value, what) or None


def tip_off_date(when: datetime) -> date:
    """The US Eastern date of an aware datetime: a 22:30 ET tip-off is that
    day even when its UTC date is the next."""
    if when.utcoffset() is None:
        raise ValueError(f"{when.isoformat()} is a naive datetime; an aware one is required")
    return when.astimezone(_EASTERN).date()


def match_game(
    index: ScheduleIndex, when: datetime, home: tuple[int, str], away: tuple[int, str]
) -> ScheduleRow:
    """A balldontlie game's schedule row: `home` and `away` are the API's
    (team id, abbreviation) pairs, `when` its aware tip-off datetime."""
    return index.match(tip_off_date(when), nba_team_id(*home), nba_team_id(*away))

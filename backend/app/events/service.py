"""Plain functions operating on an injected Session -- no service class, no
hidden session/state (KISS, wiki/CodeContext/Standards/design-principles.md,
matching app.users.service/app.posts.service/app.media.service's exact
style).

game_ids_for_team/games_by_ids are events/'s public read interface for
feed/ (a later unit, per wiki/CodeContext/Modules/0x06-feed.md's Connection
rule): feed/ owns no tables of its own, so it reads Game through here
instead of querying app.events.models directly.

validate_*/*_previews are the same for posts/' sports-data attachments
(EVENTS-009): posts/ never imports app.events.models.
"""

from __future__ import annotations

import heapq
import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, time, timedelta
from fractions import Fraction
from typing import Any, overload
from zoneinfo import ZoneInfo

from sqlalchemy import (
    RowMapping,
    Select,
    SQLColumnExpression,
    Subquery,
    Text,
    and_,
    case,
    exists,
    func,
    literal,
    or_,
    select,
)
from sqlalchemy.orm import Session, aliased
from sqlalchemy.sql.elements import ColumnElement

from app.events.dataset import season_label
from app.events.errors import (
    GameNotCompletedError,
    LinkTargetNotFoundError,
    NoGamesInScopeError,
    PlayerDidNotPlayError,
)
from app.events.franchises import FranchiseEra
from app.events.models import (
    FINALS_LABEL,
    Game,
    Player,
    PlayerGameStats,
    ScheduledGame,
    Team,
    TeamEra,
)

# Allow-list for search/'s position filter (wiki/CodeContext/Modules/
# 0x07-search.md), validated at the API boundary (unknown -> 422) --
# never interpolated into a query, only ever compared against this fixed
# set. Standard basketball position set. The NBA dataset's box scores carry
# a starter's position as G, F or C only (PlayerGameStats.starting_position,
# loaded by app.events.nba_history), so PG/SG/SF/PF never match a loaded game.
ALLOWED_POSITIONS: tuple[str, ...] = ("PG", "SG", "SF", "PF", "C", "G", "F")


def game_ids_for_team(session: Session, team_id: int) -> list[int]:
    """The ids of every Game team_id played, home or away."""
    return list(
        session.scalars(
            select(Game.id).where(or_(Game.home_team_id == team_id, Game.away_team_id == team_id))
        ).all()
    )


@dataclass(frozen=True)
class GameRef:
    """The subset of a Game row other modules (feed/, search/) may read
    through this module's public interface -- never the ORM row itself, per
    wiki/CodeContext/Modules/0x00-architecture.md "Connection rule". Same
    shape/reasoning as app.users.service.PublicProfile /
    app.media.service.MediaView."""

    id: int


def games_by_ids(session: Session, ids: Collection[int]) -> dict[int, GameRef]:
    """Batch lookup of the narrow GameRef projection, keyed by id."""
    if not ids:
        return {}

    found = session.scalars(select(Game.id).where(Game.id.in_(ids))).all()
    return {game_id: GameRef(id=game_id) for game_id in found}


def filter_games(
    session: Session,
    *,
    season: str | None,
    team_id: int | None,
    position: str | None,
    limit: int,
    offset: int,
) -> list[Game]:
    """search/'s sports-data filter (wiki/CodeContext/Modules/
    0x07-search.md): plain WHERE-clause filtering, not full-text search.
    All filters are optional and AND'd together. `team_id` matches either
    home or away. `position` matches a game when any player in its box score
    started at that position: an EXISTS on PlayerGameStats (bench rows have
    no position, so only starters can match), with the position a bound
    parameter, never string SQL. Ordered by date desc."""
    stmt = select(Game)
    if season is not None:
        stmt = stmt.where(Game.season == season)
    if team_id is not None:
        stmt = stmt.where(or_(Game.home_team_id == team_id, Game.away_team_id == team_id))
    if position is not None:
        stmt = stmt.where(
            exists().where(
                PlayerGameStats.game_id == Game.id,
                PlayerGameStats.starting_position == position,
            )
        )
    stmt = stmt.order_by(Game.date.desc()).limit(limit).offset(offset)
    return list(session.scalars(stmt).all())


def distinct_seasons(session: Session) -> list[str]:
    """Distinct `season` values across all Game rows, for search/'s "year"
    filter dropdown. Newest first (judgment call -- no ordering is
    specified by wiki/CodeContext/Modules/0x07-search.md, and most-recent-
    first is the more useful default for a dropdown)."""
    return list(session.scalars(select(Game.season).distinct().order_by(Game.season.desc())).all())


def list_games(
    session: Session,
    *,
    season: str | None,
    team_id: int | None,
    game_type: str | None,
    date_from: date | None,
    date_to: date | None,
    limit: int,
    offset: int,
) -> list[Game]:
    """GET /events/games: one page of games, newest first. Filters are
    optional and ANDed; their values are validated at the route.
    `Game.date` is a naive US-Eastern timestamp, so the bounds are whole
    calendar days and `date_to` compares against the start of the next day.
    The id tie-break keeps pages over one evening from overlapping or
    skipping a game."""
    stmt = select(Game)
    if season is not None:
        stmt = stmt.where(Game.season == season)
    if team_id is not None:
        stmt = stmt.where(or_(Game.home_team_id == team_id, Game.away_team_id == team_id))
    if game_type is not None:
        stmt = stmt.where(Game.game_type == game_type)
    if date_from is not None:
        stmt = stmt.where(Game.date >= datetime.combine(date_from, time.min))
    if date_to is not None:
        stmt = stmt.where(Game.date < datetime.combine(date_to + timedelta(days=1), time.min))
    stmt = stmt.order_by(Game.date.desc(), Game.id.desc()).limit(limit).offset(offset)
    return list(session.scalars(stmt).all())


@dataclass(frozen=True)
class TeamRef:
    id: int
    name: str
    abbreviation: str


@dataclass(frozen=True)
class Shooting:
    """Counting stats with computed percentages, for one player's line or a
    team's totals (app.events.schemas.ShootingOut)."""

    seconds_played: int
    field_goals_made: int
    field_goals_attempted: int
    field_goal_pct: float | None
    three_pointers_made: int
    three_pointers_attempted: int
    three_point_pct: float | None
    free_throws_made: int
    free_throws_attempted: int
    free_throw_pct: float | None
    offensive_rebounds: int
    defensive_rebounds: int
    rebounds: int
    assists: int
    steals: int
    blocks: int
    turnovers: int
    personal_fouls: int
    points: int


@dataclass(frozen=True)
class BoxScorePlayer(Shooting):
    # The player_game_stats row's id: a `player_game` attachment's target.
    line_id: int
    player_id: int
    first_name: str | None
    last_name: str | None
    starter: bool
    starting_position: str | None
    plus_minus: int | None


@dataclass(frozen=True)
class DidNotPlay:
    player_id: int
    first_name: str | None
    last_name: str | None
    dnp_reason: str | None


@dataclass(frozen=True)
class TeamBoxScore:
    players: list[BoxScorePlayer]
    did_not_play: list[DidNotPlay]
    totals: Shooting


@dataclass(frozen=True)
class GameDetail:
    """The read model behind GET /events/games/{id} (GameDetailOut)."""

    id: int
    nba_game_id: int
    date: datetime
    season: str
    game_type: str | None
    label: str | None
    sub_label: str | None
    series_game_number: int | None
    venue: str | None
    home_score: int
    away_score: int
    home_team: TeamRef
    away_team: TeamRef
    home_line_score: list[int] | None
    away_line_score: list[int] | None
    home_box_score: TeamBoxScore
    away_box_score: TeamBoxScore


# Summed as they are; the shooting pairs also get a percentage.
# Plus-minus is a player's figure only, never totalled.
_SUMMED_STATS: tuple[str, ...] = (
    "offensive_rebounds",
    "defensive_rebounds",
    "rebounds",
    "assists",
    "steals",
    "blocks",
    "turnovers",
    "personal_fouls",
    "points",
)
# Every counting stat: the shooting pairs, then the summed-as-they-are ones.
_COUNTING_STATS: tuple[str, ...] = (
    "field_goals_made",
    "field_goals_attempted",
    "three_pointers_made",
    "three_pointers_attempted",
    "free_throws_made",
    "free_throws_attempted",
    *_SUMMED_STATS,
)


def _pct(made: int, attempted: int) -> float | None:
    """A fraction from 0 to 1, three places, as nba.com shows it; null
    when nothing was attempted. Computed, never stored."""
    return round(made / attempted, 3) if attempted else None


def _shooting(lines: Sequence[PlayerGameStats]) -> Shooting:
    """Sums of the given played lines, percentages computed from the sums:
    one line for a player's row, all of a team's for its totals."""

    totals = {stat: sum(getattr(line, stat) for line in lines) for stat in _COUNTING_STATS}
    return _shooting_from_totals(sum(line.seconds_played or 0 for line in lines), totals)


def _shooting_from_totals(seconds_played: int, totals: Mapping[str, int]) -> Shooting:
    """A Shooting from already-summed counting stats (keyed by
    _COUNTING_STATS): the box score sums in Python, the player lines in
    Postgres, and both get their percentages here."""
    return Shooting(
        seconds_played=seconds_played,
        field_goal_pct=_pct(totals["field_goals_made"], totals["field_goals_attempted"]),
        three_point_pct=_pct(totals["three_pointers_made"], totals["three_pointers_attempted"]),
        free_throw_pct=_pct(totals["free_throws_made"], totals["free_throws_attempted"]),
        **{stat: totals[stat] for stat in _COUNTING_STATS},
    )


def _team_box_score(rows: Sequence[tuple[PlayerGameStats, Player]]) -> TeamBoxScore:
    """Played rows starters first, then by seconds played (most first),
    then player id; DNP rows apart, by player id; totals summed from the
    played rows only, never adjusted to the final score."""
    played = sorted(
        (row for row in rows if row[0].played),
        key=lambda row: (not row[0].starter, -(row[0].seconds_played or 0), row[1].id),
    )
    benched = sorted((row for row in rows if not row[0].played), key=lambda row: row[1].id)
    return TeamBoxScore(
        players=[
            BoxScorePlayer(
                **asdict(_shooting([line])),
                line_id=line.id,
                player_id=player.id,
                first_name=player.first_name,
                last_name=player.last_name,
                starter=line.starter,
                starting_position=line.starting_position,
                plus_minus=line.plus_minus,
            )
            for line, player in played
        ],
        did_not_play=[
            DidNotPlay(
                player_id=player.id,
                first_name=player.first_name,
                last_name=player.last_name,
                dnp_reason=line.dnp_reason,
            )
            for line, player in benched
        ],
        totals=_shooting([line for line, _ in played]),
    )


@dataclass(frozen=True)
class TeamEras:
    """Every stored team's franchise eras (EVENTS-026), read in one
    statement: the one place a team's identity in a season is resolved."""

    _eras: Mapping[int, tuple[FranchiseEra, ...]]
    # Each stored team's own identity, covering every season: what `of`
    # falls back to when no era covers the season.
    _stored: Mapping[int, FranchiseEra]

    def of(self, team_id: int, season: str) -> FranchiseEra:
        """The era of the team (a teams.id) in the season ("YYYY-YY"), or
        the team's stored identity when none covers it."""
        return next(
            (era for era in self._eras.get(team_id, ()) if era.covers(season)),
            self._stored[team_id],
        )


def team_eras(session: Session) -> TeamEras:
    """Every stored team with its eras: one statement (a LEFT JOIN, so a
    team with no era row is still there to fall back to)."""
    eras: dict[int, list[FranchiseEra]] = {}
    stored: dict[int, FranchiseEra] = {}
    for team, era in session.execute(
        select(Team, TeamEra).outerjoin(TeamEra, TeamEra.team_id == Team.id)
    ).tuples():
        stored[team.id] = FranchiseEra(
            nba_team_id=team.nba_team_id,
            first_season="",
            last_season=None,
            name=team.name,
            nickname=team.name,
            abbreviation=team.abbreviation,
            conference=team.conference,
            division=team.division,
        )
        if era is not None:
            eras.setdefault(team.id, []).append(
                FranchiseEra(
                    nba_team_id=team.nba_team_id,
                    first_season=era.first_season,
                    last_season=era.last_season,
                    name=era.name,
                    nickname=era.nickname,
                    abbreviation=era.abbreviation,
                    conference=era.conference,
                    division=era.division,
                )
            )
    return TeamEras({team_id: tuple(found) for team_id, found in eras.items()}, stored)


def era_covers(
    era: type[TeamEra], team_id: SQLColumnExpression[int], season: SQLColumnExpression[str]
) -> ColumnElement[bool]:
    """In a join of `era` (TeamEra, or an alias of it): the row is the era
    of that team in that season."""
    return and_(
        era.team_id == team_id,
        era.first_season <= season,
        or_(era.last_season.is_(None), season <= era.last_season),
    )


# SQL that names a team by abbreviation outer-joins TeamEra on the season
# (era_covers) and reads this: a team with no era then keeps its own.
_ERA_ABBREVIATION = func.coalesce(TeamEra.abbreviation, Team.abbreviation)


def _team_ref(team: Team, season: str, eras: TeamEras) -> TeamRef:
    era = eras.of(team.id, season)
    return TeamRef(id=team.id, name=era.name, abbreviation=era.abbreviation)


def game_detail(session: Session, game_id: int) -> GameDetail | None:
    """GET /events/games/{id}'s read model, or None for an unknown id. Three
    queries whatever the box score's size: the game with both teams, the
    eras, then every box-score row of the game with its player, grouped here by team.
    A game without rows gets empty lists and zero totals."""
    home, away = aliased(Team), aliased(Team)
    found = session.execute(
        select(Game, home, away)
        .join(home, home.id == Game.home_team_id)
        .join(away, away.id == Game.away_team_id)
        .where(Game.id == game_id)
    ).one_or_none()
    if found is None:
        return None
    game, home_team, away_team = found
    eras = team_eras(session)

    by_team: dict[int, list[tuple[PlayerGameStats, Player]]] = {
        game.home_team_id: [],
        game.away_team_id: [],
    }
    rows = session.execute(
        select(PlayerGameStats, Player)
        .join(Player, Player.id == PlayerGameStats.player_id)
        .where(PlayerGameStats.game_id == game_id)
    ).tuples()
    for line, player in rows:
        # The loader stores rows for the game's two teams only.
        by_team[line.team_id].append((line, player))

    return GameDetail(
        id=game.id,
        nba_game_id=game.nba_game_id,
        date=game.date,
        season=game.season,
        game_type=game.game_type,
        label=game.label,
        sub_label=game.sub_label,
        series_game_number=game.series_game_number,
        venue=game.venue,
        home_score=game.home_score,
        away_score=game.away_score,
        home_team=_team_ref(home_team, game.season, eras),
        away_team=_team_ref(away_team, game.season, eras),
        home_line_score=game.home_line_score,
        away_line_score=game.away_line_score,
        home_box_score=_team_box_score(by_team[game.home_team_id]),
        away_box_score=_team_box_score(by_team[game.away_team_id]),
    )


# ------------------------------------------------------------------ players
#
# EVENTS-006. Every line is computed at read time from player_game_stats:
# no aggregate table (YAGNI, wiki/CodeContext/Modules/0x02c-events-routes.md).


@dataclass(frozen=True)
class PlayerListItem:
    """One player in GET /events/players' list (PlayerListItemOut)."""

    id: int
    first_name: str | None
    last_name: str | None
    position: str | None
    jersey: str | None
    first_season: str | None
    last_season: str | None
    latest_team_abbreviation: str | None


@dataclass(frozen=True)
class StatLine(Shooting):
    """A career or season line (app.events.schemas.StatLineOut)."""

    games_played: int
    games_started: int
    points_per_game: float | None
    rebounds_per_game: float | None
    assists_per_game: float | None
    steals_per_game: float | None
    blocks_per_game: float | None
    turnovers_per_game: float | None
    three_pointers_made_per_game: float | None
    minutes_per_game: float | None
    # The sum over the played lines that recorded a plus-minus and how many
    # they were; None and 0 when none did (before 1996-97). A fact, never ranked.
    plus_minus: int | None
    plus_minus_games: int


@dataclass(frozen=True)
class SeasonLine(StatLine):
    season: str
    game_type: str
    teams: list[str]


@dataclass(frozen=True)
class PlayerDetail:
    """The read model behind GET /events/players/{id} (PlayerDetailOut)."""

    id: int
    first_name: str | None
    last_name: str | None
    birth_date: date | None
    height_inches: int | None
    weight_lbs: int | None
    country: str | None
    school: str | None
    jersey: str | None
    position: str | None
    draft_year: int | None
    draft_round: int | None
    draft_number: int | None
    first_season: str | None
    last_season: str | None
    career_regular: StatLine
    career_playoffs: StatLine
    seasons: list[SeasonLine]


@dataclass(frozen=True)
class PlayerGame:
    """One row of a player's game log (PlayerGameOut)."""

    game_id: int
    date: datetime
    season: str
    game_type: str | None
    label: str | None
    team: TeamRef
    opponent: TeamRef
    is_home: bool
    team_score: int
    opponent_score: int
    starter: bool
    starting_position: str | None
    seconds_played: int | None
    field_goals_made: int
    field_goals_attempted: int
    field_goal_pct: float | None
    three_pointers_made: int
    three_pointers_attempted: int
    three_point_pct: float | None
    free_throws_made: int
    free_throws_attempted: int
    free_throw_pct: float | None
    offensive_rebounds: int
    defensive_rebounds: int
    rebounds: int
    assists: int
    steals: int
    blocks: int
    turnovers: int
    personal_fouls: int
    points: int
    plus_minus: int | None
    dnp_reason: str | None


# The game types a career or season line counts: play-in and the NBA Cup
# final are in neither, the NBA's own rule (Prompts/06, decision 5).
LINE_GAME_TYPES: tuple[str, ...] = ("regular", "playoffs")

# The aggregates a line is built from, named as StatLine names them.
_LINE_KEYS: tuple[str, ...] = (
    "games_played",
    "games_started",
    "seconds_played",
    "plus_minus_games",
    *_COUNTING_STATS,
)

_PCTS: tuple[str, ...] = ("field_goal_pct", "three_point_pct", "free_throw_pct")

# LIKE's escape character for the name search's patterns.
_LIKE_ESCAPE = "\\"


def _folded(value: SQLColumnExpression[str | None]) -> ColumnElement[str]:
    """Lower-cased and accent-stripped (Postgres `unaccent`), so a name
    typed without its diacritics or in any case still compares equal."""
    return func.lower(func.unaccent(value, type_=Text), type_=Text)


def _escape_like(word: str) -> str:
    """`word` with LIKE's wildcards and the escape character made literal."""
    return (
        word.replace(_LIKE_ESCAPE, _LIKE_ESCAPE * 2)
        .replace("%", _LIKE_ESCAPE + "%")
        .replace("_", _LIKE_ESCAPE + "_")
    )


def _name_word_matches(word: str) -> ColumnElement[bool]:
    """`word` is a prefix of the first or the last name, case- and accent-
    insensitively. The word is a bound parameter, never string SQL."""
    pattern = _folded(literal(_escape_like(word), Text)).concat("%")
    return or_(
        _folded(Player.first_name).like(pattern, escape=_LIKE_ESCAPE),
        _folded(Player.last_name).like(pattern, escape=_LIKE_ESCAPE),
    )


def list_players(
    session: Session,
    *,
    q: str | None,
    season: str | None,
    limit: int,
    offset: int,
) -> list[PlayerListItem]:
    """GET /events/players: one page ordered by last name, first name, id.
    `q` (already trimmed and length-checked at the route) matches when
    every whitespace-separated word is a prefix of either name. `season`
    keeps players with a played row in it. Two queries: the page, then each
    paged player's newest box-score row's team (DNP rows included), by game
    date then game id. No index: unaccent() is not IMMUTABLE, and ~2,400
    players are a sequential scan (measured, 0x02c-events-routes.md)."""
    stmt = select(Player)
    if q is not None:
        stmt = stmt.where(*(_name_word_matches(word) for word in q.split()))
    if season is not None:
        stmt = stmt.where(
            exists()
            .where(
                PlayerGameStats.player_id == Player.id,
                PlayerGameStats.played,
                Game.id == PlayerGameStats.game_id,
                Game.season == season,
            )
            .correlate(Player)
        )
    stmt = stmt.order_by(Player.last_name, Player.first_name, Player.id).limit(limit).offset(offset)
    players = list(session.scalars(stmt).all())
    if not players:
        return []

    # A Result has .keys(), so dict() would read it as a mapping.
    latest = {
        player_id: abbreviation
        for player_id, abbreviation in session.execute(
            select(PlayerGameStats.player_id, _ERA_ABBREVIATION)
            .join(Game, Game.id == PlayerGameStats.game_id)
            .join(Team, Team.id == PlayerGameStats.team_id)
            .outerjoin(TeamEra, era_covers(TeamEra, Team.id, Game.season))
            .where(PlayerGameStats.player_id.in_([player.id for player in players]))
            .distinct(PlayerGameStats.player_id)
            .order_by(PlayerGameStats.player_id, Game.date.desc(), Game.id.desc())
        ).tuples()
    }
    return [
        PlayerListItem(
            id=player.id,
            first_name=player.first_name,
            last_name=player.last_name,
            position=player.position,
            jersey=player.jersey,
            first_season=player.first_season,
            last_season=player.last_season,
            latest_team_abbreviation=latest.get(player.id),
        )
        for player in players
    ]


def _line_columns() -> list[ColumnElement[int] | ColumnElement[int | None]]:
    """The aggregates of a line, labelled with _LINE_KEYS."""
    return [
        func.count().label("games_played"),
        func.count().filter(PlayerGameStats.starter).label("games_started"),
        func.sum(PlayerGameStats.seconds_played).label("seconds_played"),
        *(func.sum(getattr(PlayerGameStats, stat)).label(stat) for stat in _COUNTING_STATS),
        # SUM and COUNT both skip nulls: a null sum means no line recorded one.
        func.sum(PlayerGameStats.plus_minus).label("plus_minus"),
        func.count(PlayerGameStats.plus_minus).label("plus_minus_games"),
    ]


def _per_game(total: float, games: int) -> float | None:
    return round(total / games, 1) if games else None


def _line_values(row: RowMapping) -> dict[str, int]:
    """One GROUP BY row of _line_columns(), keyed by _LINE_KEYS. A group
    has at least one played row, so no sum is null."""
    return {key: int(row[key]) for key in _LINE_KEYS}


def _line_plus_minus(row: RowMapping) -> int | None:
    """The line's plus-minus total: null when no played line recorded one."""
    total = row["plus_minus"]
    return None if total is None else int(total)


# A line with no game: zeros, so null averages and percentages.
_NO_GAMES: dict[str, int] = dict.fromkeys(_LINE_KEYS, 0)


def _stat_line(values: Mapping[str, int], plus_minus: int | None) -> StatLine:
    """A StatLine from summed values keyed by _LINE_KEYS. Percentages are
    the box score's (_shooting_from_totals, _pct); averages one place."""
    games = values["games_played"]
    totals = {stat: values[stat] for stat in _COUNTING_STATS}
    return StatLine(
        **asdict(_shooting_from_totals(values["seconds_played"], totals)),
        games_played=games,
        games_started=values["games_started"],
        plus_minus=plus_minus,
        plus_minus_games=values["plus_minus_games"],
        points_per_game=_per_game(totals["points"], games),
        rebounds_per_game=_per_game(totals["rebounds"], games),
        assists_per_game=_per_game(totals["assists"], games),
        steals_per_game=_per_game(totals["steals"], games),
        blocks_per_game=_per_game(totals["blocks"], games),
        turnovers_per_game=_per_game(totals["turnovers"], games),
        three_pointers_made_per_game=_per_game(totals["three_pointers_made"], games),
        minutes_per_game=_per_game(values["seconds_played"] / 60, games),
    )


def player_detail(session: Session, player_id: int) -> PlayerDetail | None:
    """GET /events/players/{id}'s read model, or None for an unknown id.
    Four queries whatever the career's length: the player, the career lines
    (GROUP BY game type), the season lines (GROUP BY season and game type)
    and each season's teams in the order first played. Only played rows of
    LINE_GAME_TYPES games count."""
    player = session.get(Player, player_id)
    if player is None:
        return None

    counted = (
        PlayerGameStats.player_id == player_id,
        PlayerGameStats.played,
        Game.game_type.in_(LINE_GAME_TYPES),
    )
    joined = select().select_from(PlayerGameStats).join(Game, Game.id == PlayerGameStats.game_id)

    careers = {
        row.game_type: _stat_line(_line_values(row._mapping), _line_plus_minus(row._mapping))
        for row in session.execute(
            joined.add_columns(Game.game_type, *_line_columns())
            .where(*counted)
            .group_by(Game.game_type)
        )
    }

    teams: dict[tuple[str, str], list[str]] = {}
    for season, game_type, abbreviation in session.execute(
        joined.add_columns(Game.season, Game.game_type, _ERA_ABBREVIATION)
        .join(Team, Team.id == PlayerGameStats.team_id)
        .outerjoin(TeamEra, era_covers(TeamEra, Team.id, Game.season))
        .where(*counted)
        .group_by(Game.season, Game.game_type, Team.id, _ERA_ABBREVIATION)
        .order_by(func.min(Game.date), func.min(Game.id))
    ).tuples():
        teams.setdefault((season, game_type), []).append(abbreviation)

    seasons = [
        SeasonLine(
            **asdict(_stat_line(_line_values(row._mapping), _line_plus_minus(row._mapping))),
            season=row.season,
            game_type=row.game_type,
            teams=teams[(row.season, row.game_type)],
        )
        for row in session.execute(
            joined.add_columns(Game.season, Game.game_type, *_line_columns())
            .where(*counted)
            .group_by(Game.season, Game.game_type)
            # Newest season first; within one, "regular" before "playoffs".
            .order_by(Game.season.desc(), Game.game_type.desc())
        )
    ]

    return PlayerDetail(
        id=player.id,
        first_name=player.first_name,
        last_name=player.last_name,
        birth_date=player.birth_date,
        height_inches=player.height_inches,
        weight_lbs=player.weight_lbs,
        country=player.country,
        school=player.school,
        jersey=player.jersey,
        position=player.position,
        draft_year=player.draft_year,
        draft_round=player.draft_round,
        draft_number=player.draft_number,
        first_season=player.first_season,
        last_season=player.last_season,
        career_regular=careers.get("regular") or _stat_line(_NO_GAMES, None),
        career_playoffs=careers.get("playoffs") or _stat_line(_NO_GAMES, None),
        seasons=seasons,
    )


def player_games(
    session: Session,
    player_id: int,
    *,
    season: str | None,
    game_type: str | None,
    limit: int,
    offset: int,
) -> list[PlayerGame] | None:
    """GET /events/players/{id}/games: one page of the player's box-score
    rows, played and did-not-play, every game type, newest first by game
    date then game id; None for an unknown player. Three queries whatever the
    career's length: the player, the page with both teams, then the eras. Filters are
    optional and ANDed; their values are validated at the route."""
    if session.get(Player, player_id) is None:
        return None

    team, opponent = aliased(Team), aliased(Team)
    is_home = Game.home_team_id == PlayerGameStats.team_id
    stmt = (
        select(PlayerGameStats, Game, team, opponent)
        .join(Game, Game.id == PlayerGameStats.game_id)
        .join(team, team.id == PlayerGameStats.team_id)
        .join(
            opponent,
            opponent.id == case((is_home, Game.away_team_id), else_=Game.home_team_id),
        )
        .where(PlayerGameStats.player_id == player_id)
    )
    if season is not None:
        stmt = stmt.where(Game.season == season)
    if game_type is not None:
        stmt = stmt.where(Game.game_type == game_type)
    stmt = stmt.order_by(Game.date.desc(), Game.id.desc()).limit(limit).offset(offset)

    rows: list[PlayerGame] = []
    eras = team_eras(session)
    for line, game, own, other in session.execute(stmt).tuples():
        home = game.home_team_id == line.team_id
        shooting = _shooting([line])
        rows.append(
            PlayerGame(
                **{stat: getattr(shooting, stat) for stat in (*_COUNTING_STATS, *_PCTS)},
                game_id=game.id,
                date=game.date,
                season=game.season,
                game_type=game.game_type,
                label=game.label,
                team=_team_ref(own, game.season, eras),
                opponent=_team_ref(other, game.season, eras),
                is_home=home,
                team_score=game.home_score if home else game.away_score,
                opponent_score=game.away_score if home else game.home_score,
                starter=line.starter,
                starting_position=line.starting_position,
                seconds_played=line.seconds_played,
                plus_minus=line.plus_minus,
                dnp_reason=line.dnp_reason,
            )
        )
    return rows


# ------------------------------------------------------------------ seasons
#
# EVENTS-007. Standings, the champion, stat leaders and a team's season,
# computed at read time with GROUP BY in Postgres: no aggregate table.
# Each read model is None for a season with no stored game (the route's 404).

# Only `regular` games make a record: NBA Cup group and knockout games are
# regular; play-in, playoffs and the cup final are not (decision 5).
REGULAR = "regular"

# The ordering standings apply; the NBA's own tie-breakers are not.
STANDINGS_TIE_BREAK = "Win percentage, then wins, then team name (NBA tie-breakers not applied)"

# FINALS_LABEL (app.events.models, where the Finals index needs it) names
# every Finals game.
FINALS_WINS = 4

# The box-score column behind each leaders `stat`; threes are made threes.
LEADER_STATS: dict[str, str] = {
    "points": "points",
    "rebounds": "rebounds",
    "assists": "assists",
    "steals": "steals",
    "blocks": "blocks",
    "threes": "three_pointers_made",
}

# From 2023-24 the NBA requires 65 games for awards and leaderboards. A
# season in progress (no champion yet) asks for the games on pace for it:
# ceil(65 x T / SEASON_GAMES), at most 65, T the most team games so far
# (EVENTS-017).
GAMES_RULE_FROM = "2023-24"
GAMES_RULE_MINIMUM = 65
# A regular season's games per team: what the on-pace minimums scale by.
SEASON_GAMES = 82
# Before it, 70 % of the most games any team played, rounded up: the proxy
# the human accepted for the NBA's per-stat minimums (Prompts/06).
TEAM_GAMES_PERCENT = 70


@dataclass(frozen=True)
class Record:
    """A team's regular-season record, with home and away splits."""

    wins: int
    losses: int
    home_wins: int
    home_losses: int
    away_wins: int
    away_losses: int


_NO_RECORD = Record(0, 0, 0, 0, 0, 0)


@dataclass(frozen=True)
class StandingRow(Record):
    team: TeamRef
    win_pct: float
    games_behind: float


@dataclass(frozen=True)
class DivisionStandings:
    division: str
    teams: list[StandingRow]


@dataclass(frozen=True)
class ConferenceStandings:
    conference: str
    divisions: list[DivisionStandings]


@dataclass(frozen=True)
class Standings:
    """The read model behind GET /events/seasons/{season}/standings."""

    season: str
    tie_break: str
    conferences: list[ConferenceStandings]


@dataclass(frozen=True)
class Champion:
    """GET /events/seasons/{season}/champion: all three null until a team
    has won FINALS_WINS Finals games."""

    season: str
    champion: TeamRef | None
    runner_up: TeamRef | None
    result: str | None


@dataclass(frozen=True)
class Leader:
    player_id: int
    first_name: str | None
    last_name: str | None
    teams: list[str]
    games_played: int
    average: float


@dataclass(frozen=True)
class Leaders:
    """GET /events/seasons/{season}/leaders: the rule applied, its minimum
    (0 for the playoffs) and the leaders."""

    season: str
    stat: str
    game_type: str
    rule: str
    minimum_games: int
    leaders: list[Leader]


# GET /events/seasons/{season}/leader-boards (EVENTS-017). A count board
# ranks by per-game average of its column; a percentage board by total made
# / total attempted, with a made minimum (the NBA's 300 field goals and 82
# threes, on pace while the season is in progress).
COUNT_BOARDS: dict[str, str] = {
    "points": "points",
    "assists": "assists",
    "rebounds": "rebounds",
    "blocks": "blocks",
    "steals": "steals",
    "field_goals_made": "field_goals_made",
    "threes": "three_pointers_made",
    "field_goals_attempted": "field_goals_attempted",
    "three_pointers_attempted": "three_pointers_attempted",
}


@dataclass(frozen=True)
class PercentageBoard:
    made: str
    attempted: str
    minimum_made: int
    noun: str


PERCENTAGE_BOARDS: dict[str, PercentageBoard] = {
    "field_goal_pct": PercentageBoard(
        "field_goals_made", "field_goals_attempted", 300, "field goals made"
    ),
    "three_point_pct": PercentageBoard(
        "three_pointers_made", "three_pointers_attempted", 82, "threes made"
    ),
}

# The human's order (2026-11-07).
BOARD_ORDER: tuple[str, ...] = (
    "points",
    "assists",
    "rebounds",
    "blocks",
    "steals",
    "field_goals_made",
    "threes",
    "field_goal_pct",
    "three_point_pct",
    "field_goals_attempted",
    "three_pointers_attempted",
)


@dataclass(frozen=True)
class BoardLeader:
    """`value` is the per-game average (one place) on a count board, and
    made / attempted (0-1, three places) on a percentage board, which also
    carries the totals."""

    player_id: int
    first_name: str | None
    last_name: str | None
    teams: list[str]
    games_played: int
    value: float
    made: int | None = None
    attempted: int | None = None


@dataclass(frozen=True)
class LeaderBoard:
    stat: str
    rule: str
    minimum_made: int | None
    leaders: list[BoardLeader]


@dataclass(frozen=True)
class LeaderBoards:
    """GET /events/seasons/{season}/leader-boards."""

    season: str
    complete: bool
    rule: str
    minimum_games: int
    boards: list[LeaderBoard]


@dataclass(frozen=True)
class TeamSeasonGame:
    game_id: int
    date: datetime
    game_type: str | None
    label: str | None
    sub_label: str | None
    opponent: TeamRef
    is_home: bool
    team_score: int
    opponent_score: int
    won: bool


@dataclass(frozen=True)
class SeasonTeam:
    """The team of a team-season page, as it was that season (TeamOut's
    fields: the era's name, abbreviation, conference and division)."""

    id: int
    nba_team_id: int
    name: str
    abbreviation: str
    conference: str
    division: str
    logo_url: str | None


@dataclass(frozen=True)
class TeamSeason:
    """GET /events/teams/{team_id}/seasons/{season}."""

    season: str
    team: SeasonTeam
    record: Record
    games: list[TeamSeasonGame]


def season_has_games(session: Session, season: str) -> bool:
    """Whether any game of any type is stored for `season`."""
    return bool(session.scalar(select(exists().where(Game.season == season))))


def _team_won() -> ColumnElement[bool]:
    """In a query joining Team to the games it played: it won this one."""
    return case(
        (Game.home_team_id == Team.id, Game.home_score > Game.away_score),
        else_=Game.away_score > Game.home_score,
    )


def _team_games(*columns: ColumnElement[Any]) -> Select[Any]:
    """Team joined to every game it played, home or away, one group per
    team: `columns` are its aggregates."""
    return (
        select(Team, *columns)
        .join(Game, or_(Game.home_team_id == Team.id, Game.away_team_id == Team.id))
        .group_by(Team.id)
    )


@overload
def _records(
    session: Session, season: str, team_id: int | None = None
) -> list[tuple[Team, Record]]: ...


@overload
def _records(
    session: Session, season: set[str], team_id: int | None = None
) -> list[tuple[str, Team, Record]]: ...


def _records(
    session: Session, season: str | set[str], team_id: int | None = None
) -> list[tuple[Team, Record]] | list[tuple[str, Team, Record]]:
    """Regular records in one season, or batched across seasons in one GROUP BY.
    A team without a regular game has no row. Single-season callers retain
    their (team, record) projection; batched callers also get the season.
    """
    won, is_home = _team_won(), Game.home_team_id == Team.id
    seasons = [season] if isinstance(season, str) else season
    stmt = (
        _team_games(
            Game.season.label("season"),
            func.count().filter(won),
            func.count().filter(~won),
            func.count().filter(is_home, won),
            func.count().filter(is_home, ~won),
            func.count().filter(~is_home, won),
            func.count().filter(~is_home, ~won),
        )
        .where(Game.season.in_(seasons), Game.game_type == REGULAR)
        .group_by(Game.season)
    )
    if team_id is not None:
        stmt = stmt.where(Team.id == team_id)
    rows = [(year, team, Record(*counts)) for team, year, *counts in session.execute(stmt).tuples()]
    if isinstance(season, str):
        return [(team, record) for _, team, record in rows]
    return rows


def _standing_order(entry: tuple[Team, Record]) -> tuple[Fraction, int, str]:
    """The shared standings order, using an exact fraction before display rounding."""
    team, record = entry
    return (-Fraction(record.wins, record.wins + record.losses), -record.wins, team.name)


@dataclass(frozen=True)
class RecentRecord:
    wins: int
    losses: int


@dataclass(frozen=True)
class RecentGame:
    id: int
    date: datetime
    season: str
    game_type: str | None
    label: str | None
    home_team: TeamRef
    away_team: TeamRef
    home_score: int
    away_score: int
    home_rank: int
    away_rank: int
    home_record: RecentRecord
    away_record: RecentRecord


def recent_games(session: Session, limit: int) -> list[RecentGame]:
    """Completed games on the newest `limit` calendar dates, newest date first.

    Each date has at least one game, so `limit` dates always fill the list
    when that many completed games exist. Order: calendar date (as stored)
    descending, then the two teams' season rank sum ascending, then start
    time and id descending.

    Four statements regardless of candidates, seasons or limit: candidates
    (including the dates subquery), all teams, then batched regular records,
    then the eras (each team is named as it was in its game's season).
    The completed date expression matches ix_games_completed_date exactly.
    """
    day = func.date(Game.date)
    dates = select(day).where(Game.completed).distinct().order_by(day.desc()).limit(limit)
    candidates = list(session.scalars(select(Game).where(Game.completed, day.in_(dates))))
    teams = {team.id: team for team in session.scalars(select(Team))}
    eras = team_eras(session)
    seasons = {game.season for game in candidates}
    by_season: dict[str, list[tuple[Team, Record]]] = {season: [] for season in seasons}
    records: dict[tuple[str, int], Record] = {}
    for season, team, record in _records(session, seasons):
        by_season[season].append((team, record))
        records[season, team.id] = record
    ranks: dict[tuple[str, int], int] = {}
    for season, entries in by_season.items():
        ordered = [team for team, _ in sorted(entries, key=_standing_order)]
        recorded = {team.id for team in ordered}
        ordered.extend(
            sorted((t for t in teams.values() if t.id not in recorded), key=lambda t: t.name)
        )
        ranks.update({(season, team.id): rank for rank, team in enumerate(ordered, 1)})
    # Stable passes, last key first: newest date, then rank sum, then the
    # full start time and id descending for equal sums on one date.
    candidates.sort(key=lambda game: (game.date, game.id), reverse=True)
    candidates.sort(
        key=lambda game: (
            ranks[game.season, game.home_team_id] + ranks[game.season, game.away_team_id]
        )
    )
    candidates.sort(key=lambda game: game.date.date(), reverse=True)

    def record_for(game: Game, team_id: int) -> RecentRecord:
        record = records.get((game.season, team_id), _NO_RECORD)
        return RecentRecord(record.wins, record.losses)

    return [
        RecentGame(
            id=game.id,
            date=game.date,
            season=game.season,
            game_type=game.game_type,
            label=game.label,
            home_team=_team_ref(teams[game.home_team_id], game.season, eras),
            away_team=_team_ref(teams[game.away_team_id], game.season, eras),
            home_score=game.home_score,
            away_score=game.away_score,
            home_rank=ranks[game.season, game.home_team_id],
            away_rank=ranks[game.season, game.away_team_id],
            home_record=record_for(game, game.home_team_id),
            away_record=record_for(game, game.away_team_id),
        )
        for game in candidates[:limit]
    ]


def standings(session: Session, season: str) -> Standings | None:
    """Regular-season standings by conference, then division, as the season
    had them (each team's era: its name, conference and division then). Three
    queries: the season check, one GROUP BY and the eras. Within a conference, teams are
    ordered by win percentage (exact, not the rounded figure), then wins,
    then name; games behind is against the first of that order."""
    if not season_has_games(session, season):
        return None

    eras = team_eras(session)
    by_conference: dict[str, list[tuple[Team, Record]]] = {}
    for entry in sorted(_records(session, season), key=_standing_order):
        by_conference.setdefault(eras.of(entry[0].id, season).conference, []).append(entry)

    conferences = []
    for conference, entries in sorted(by_conference.items()):
        leader = entries[0][1]
        divisions: dict[str, list[StandingRow]] = {}
        for team, record in entries:
            behind = (leader.wins - record.wins) + (record.losses - leader.losses)
            divisions.setdefault(eras.of(team.id, season).division, []).append(
                StandingRow(
                    **asdict(record),
                    team=_team_ref(team, season, eras),
                    # A listed team has played, so the percentage is never null.
                    win_pct=_pct(record.wins, record.wins + record.losses) or 0.0,
                    games_behind=behind / 2,
                )
            )
        conferences.append(
            ConferenceStandings(
                conference=conference,
                divisions=[
                    DivisionStandings(division=division, teams=rows)
                    for division, rows in sorted(divisions.items())
                ],
            )
        )
    return Standings(season=season, tie_break=STANDINGS_TIE_BREAK, conferences=conferences)


# The champion rule, shared by `champion` and the records (EVENTS-010's
# team-championships and player-championships), so they agree by
# construction: per season, the Finals teams ordered by their Finals wins,
# then team id; the first is the champion once it has FINALS_WINS wins.


def _finals_wins() -> ColumnElement[int]:
    """In a _finals_teams query: the team's wins in its Finals games."""
    return func.count().filter(_team_won())


def _finals_teams(*columns: ColumnElement[Any] | type[Team]) -> Select[Any]:
    """Team joined to the `playoffs` games labelled FINALS_LABEL it played,
    one group per team (add Game.season to the group for several seasons)."""
    return (
        select(*columns)
        .select_from(Team)
        .join(Game, or_(Game.home_team_id == Team.id, Game.away_team_id == Team.id))
        .where(Game.game_type == "playoffs", Game.label == FINALS_LABEL)
        .group_by(Team.id)
    )


def _finals_order(wins: ColumnElement[int]) -> tuple[Any, ...]:
    """The champion rule's order of a season's Finals teams."""
    return (wins.desc(), Team.id)


def season_champions() -> Subquery:
    """One row (season, team_id) per season with a champion, by the rule
    `champion` applies: in one statement, a window over every season's
    Finals wins per team. For EVENTS-010's records."""
    wins = _finals_wins()
    ranked = (
        _finals_teams(
            Game.season.label("season"),
            Team.id.label("team_id"),
            wins.label("wins"),
            func.row_number()
            .over(partition_by=Game.season, order_by=_finals_order(wins))
            .label("place"),
        )
        .group_by(Game.season)
        .subquery("finals_teams")
    )
    return (
        select(ranked.c.season, ranked.c.team_id)
        .where(ranked.c.place == 1, ranked.c.wins >= FINALS_WINS)
        .subquery("season_champions")
    )


def _finals(session: Session, season: str) -> list[tuple[Team, int]]:
    """The season's Finals teams with their Finals wins, in the champion
    rule's order. One query."""
    wins = _finals_wins()
    return [
        (team, int(won))
        for team, won in session.execute(
            _finals_teams(Team, wins).where(Game.season == season).order_by(*_finals_order(wins))
        ).tuples()
    ]


def _crowned(finals: Sequence[tuple[Team, int]]) -> bool:
    """Whether _finals' result names a champion."""
    return bool(finals) and finals[0][1] >= FINALS_WINS


def champion(session: Session, season: str) -> Champion | None:
    """The team with FINALS_WINS wins in the season's `playoffs` games
    labelled FINALS_LABEL, the other Finals team and the series score. Three
    queries: the season check, one GROUP BY of Finals wins per team and, once
    crowned, the eras."""
    if not season_has_games(session, season):
        return None

    finals = _finals(session, season)
    if not _crowned(finals):
        return Champion(season=season, champion=None, runner_up=None, result=None)
    (winner, won), *others = finals
    runner_up, lost = others[0] if others else (None, 0)
    eras = team_eras(session)
    return Champion(
        season=season,
        champion=_team_ref(winner, season, eras),
        runner_up=_team_ref(runner_up, season, eras) if runner_up is not None else None,
        result=f"{won}-{lost}",
    )


def _ceiling(numerator: int, denominator: int) -> int:
    """numerator / denominator rounded up, in integers (0.7 * 10 is
    7.000000000000001 in floating point)."""
    return -(-numerator // denominator)


def _on_pace(base: int, team_games: int, complete: bool) -> int:
    """`base` once the season is complete; while it is in progress, the
    share of it on pace over SEASON_GAMES games, rounded up, at most `base`."""
    if complete:
        return base
    return min(base, _ceiling(base * team_games, SEASON_GAMES))


@dataclass(frozen=True)
class GamesRule:
    """The regular season's games minimum for leaders. `complete`: the
    season has a champion (`champion`'s rule); `team_games`: the most
    regular-season games any team has played."""

    complete: bool
    team_games: int
    minimum: int
    rule: str


def _games_rule(session: Session, season: str) -> GamesRule:
    """The regular season's games rule, shared by `leaders`,
    `leader_boards` and app.events.player_ranks. One query: whether a
    Finals team has FINALS_WINS wins (`champion`'s rule) and the most team
    games."""
    crowned = (
        _finals_teams(Team)
        .where(Game.season == season)
        .having(_finals_wins() >= FINALS_WINS)
        .exists()
    )
    per_team = (
        _team_games(func.count().label("games"))
        .where(Game.season == season, Game.game_type == REGULAR)
        .subquery()
    )
    complete, most_games = session.execute(
        select(crowned, select(func.max(per_team.c.games)).scalar_subquery())
    ).one()
    team_games = int(most_games or 0)
    # "YYYY-YY" strings order as their seasons do.
    if season < GAMES_RULE_FROM:
        minimum = _ceiling(team_games * TEAM_GAMES_PERCENT, 100)
        rule = f"{TEAM_GAMES_PERCENT}% of {team_games} team games, rounded up: {minimum}"
    elif complete:
        minimum = GAMES_RULE_MINIMUM
        rule = f"{GAMES_RULE_MINIMUM} games (NBA rule from {GAMES_RULE_FROM})"
    else:
        minimum = _on_pace(GAMES_RULE_MINIMUM, team_games, complete)
        rule = (
            f"a player needs {minimum} games so far to qualify "
            f"(the full-season rule is {GAMES_RULE_MINIMUM})"
        )
    return GamesRule(complete=bool(complete), team_games=team_games, minimum=minimum, rule=rule)


def _player_totals(
    season: str, game_type: str, minimum: int, *totals: ColumnElement[Any]
) -> Select[Any]:
    """One GROUP BY per player over their played rows of `game_type` games
    in `season`, among those with `minimum` games: id, names, the team
    abbreviations, games played, then `totals`."""
    games = func.count()
    return (
        select(
            Player.id,
            Player.first_name,
            Player.last_name,
            func.array_agg(_ERA_ABBREVIATION.distinct()),
            games,
            *totals,
        )
        .select_from(PlayerGameStats)
        .join(Game, Game.id == PlayerGameStats.game_id)
        .join(Player, Player.id == PlayerGameStats.player_id)
        .join(Team, Team.id == PlayerGameStats.team_id)
        .outerjoin(TeamEra, era_covers(TeamEra, Team.id, Game.season))
        .where(Game.season == season, Game.game_type == game_type, PlayerGameStats.played)
        .group_by(Player.id)
        .having(games >= minimum)
    )


def leaders(
    session: Session, season: str, *, stat: str, game_type: str, limit: int
) -> Leaders | None:
    """The top `limit` players by per-game average of `stat` over their
    played rows of `game_type` games, among those with _games_rule's
    minimum (none in the playoffs); ordered by the exact average, then
    player id. Three queries for the regular season (the season check,
    _games_rule's one, one GROUP BY per player), two for the playoffs."""
    if not season_has_games(session, season):
        return None

    if game_type == REGULAR:
        games_rule = _games_rule(session, season)
        minimum, rule = games_rule.minimum, games_rule.rule
    else:
        minimum, rule = 0, "No minimum in the playoffs"
    column = getattr(PlayerGameStats, LEADER_STATS[stat])
    rows = session.execute(
        _player_totals(season, game_type, minimum, func.sum(column))
        .order_by(func.avg(column).desc(), Player.id)
        .limit(limit)
    ).tuples()
    return Leaders(
        season=season,
        stat=stat,
        game_type=game_type,
        rule=rule,
        minimum_games=minimum,
        leaders=[
            Leader(
                player_id=player_id,
                first_name=first_name,
                last_name=last_name,
                teams=list(teams),
                games_played=played,
                # A group has at least one played row, so never null.
                average=_per_game(total, played) or 0.0,
            )
            for player_id, first_name, last_name, teams, played, total in rows
        ],
    )


# Every column a board reads, once each: what leader_boards sums.
_BOARD_COLUMNS: tuple[str, ...] = tuple(dict.fromkeys(COUNT_BOARDS.values()))


@dataclass(frozen=True)
class _PlayerTotals:
    """One row of leader_boards' GROUP BY: `totals` keyed by _BOARD_COLUMNS."""

    player_id: int
    first_name: str | None
    last_name: str | None
    teams: list[str]
    games_played: int
    totals: dict[str, int]

    def leader(
        self, value: float, made: int | None = None, attempted: int | None = None
    ) -> BoardLeader:
        return BoardLeader(
            player_id=self.player_id,
            first_name=self.first_name,
            last_name=self.last_name,
            teams=self.teams,
            games_played=self.games_played,
            value=value,
            made=made,
            attempted=attempted,
        )


def _count_board(
    stat: str, rows: Sequence[_PlayerTotals], games_rule: GamesRule, limit: int
) -> LeaderBoard:
    """By exact per-game average of the stat's column, then player id."""
    column = COUNT_BOARDS[stat]
    top = heapq.nsmallest(
        limit,
        rows,
        key=lambda row: (-Fraction(row.totals[column], row.games_played), row.player_id),
    )
    return LeaderBoard(
        stat=stat,
        rule=f"Per-game average, at least {games_rule.minimum} games",
        minimum_made=None,
        leaders=[
            # A group has at least one played row, so never null.
            row.leader(_per_game(row.totals[column], row.games_played) or 0.0)
            for row in top
        ],
    )


def _percentage_board(
    stat: str, rows: Sequence[_PlayerTotals], games_rule: GamesRule, limit: int
) -> LeaderBoard:
    """By exact made / attempted, then player id, among those with the made
    minimum and at least one attempt."""
    board = PERCENTAGE_BOARDS[stat]
    minimum_made = _on_pace(board.minimum_made, games_rule.team_games, games_rule.complete)
    made_rule = f"{minimum_made} {board.noun}"
    if not games_rule.complete:
        made_rule += (
            f" (on pace for {board.minimum_made}, with {games_rule.team_games} team games played)"
        )
    eligible = [
        row
        for row in rows
        if row.totals[board.attempted] > 0 and row.totals[board.made] >= minimum_made
    ]
    top = heapq.nsmallest(
        limit,
        eligible,
        key=lambda row: (
            -Fraction(row.totals[board.made], row.totals[board.attempted]),
            row.player_id,
        ),
    )
    return LeaderBoard(
        stat=stat,
        rule=f"Made / attempted, at least {games_rule.minimum} games and {made_rule}",
        minimum_made=minimum_made,
        leaders=[
            row.leader(
                # The box score's percentage rule; eligible rows have an attempt.
                _pct(row.totals[board.made], row.totals[board.attempted]) or 0.0,
                made=row.totals[board.made],
                attempted=row.totals[board.attempted],
            )
            for row in top
        ],
    )


def leader_boards(session: Session, season: str, *, limit: int) -> LeaderBoards | None:
    """Every board in BOARD_ORDER, regular season only, each its top
    `limit` among players with _games_rule's minimum. Three queries
    whatever the season's size or the number of boards: the season check,
    _games_rule's one and one GROUP BY per player summing every column;
    the boards are ranked in Python from that one result."""
    if not season_has_games(session, season):
        return None

    games_rule = _games_rule(session, season)
    result = session.execute(
        _player_totals(
            season,
            REGULAR,
            games_rule.minimum,
            *(func.sum(getattr(PlayerGameStats, column)) for column in _BOARD_COLUMNS),
        )
    ).tuples()
    rows = [
        _PlayerTotals(
            player_id=player_id,
            first_name=first_name,
            last_name=last_name,
            teams=list(teams),
            games_played=played,
            totals={
                column: int(total) for column, total in zip(_BOARD_COLUMNS, totals, strict=True)
            },
        )
        for player_id, first_name, last_name, teams, played, *totals in result
    ]
    return LeaderBoards(
        season=season,
        complete=games_rule.complete,
        rule=games_rule.rule,
        minimum_games=games_rule.minimum,
        boards=[
            (_percentage_board if stat in PERCENTAGE_BOARDS else _count_board)(
                stat, rows, games_rule, limit
            )
            for stat in BOARD_ORDER
        ],
    )


def team_season(session: Session, team_id: int, season: str) -> TeamSeason | None:
    """One team's season: its regular-season record and every one of its
    games, of every type, newest first. Five queries whatever the season's
    size: the team, the season check, the record, the games with their
    opponents and the eras. None for an unknown team or a season with no stored game."""
    team = session.get(Team, team_id)
    if team is None or not season_has_games(session, season):
        return None

    record = next((found for _, found in _records(session, season, team_id)), _NO_RECORD)
    eras = team_eras(session)
    opponent = aliased(Team)
    is_home = Game.home_team_id == team_id
    games = []
    for game, other in session.execute(
        select(Game, opponent)
        .join(opponent, opponent.id == case((is_home, Game.away_team_id), else_=Game.home_team_id))
        .where(Game.season == season, or_(is_home, Game.away_team_id == team_id))
        .order_by(Game.date.desc(), Game.id.desc())
    ).tuples():
        home = game.home_team_id == team_id
        own, theirs = (
            (game.home_score, game.away_score) if home else (game.away_score, game.home_score)
        )
        games.append(
            TeamSeasonGame(
                game_id=game.id,
                date=game.date,
                game_type=game.game_type,
                label=game.label,
                sub_label=game.sub_label,
                opponent=_team_ref(other, season, eras),
                is_home=home,
                team_score=own,
                opponent_score=theirs,
                won=own > theirs,
            )
        )
    era = eras.of(team.id, season)
    named = SeasonTeam(
        id=team.id,
        nba_team_id=team.nba_team_id,
        name=era.name,
        abbreviation=era.abbreviation,
        conference=era.conference,
        division=era.division,
        logo_url=team.logo_url,
    )
    return TeamSeason(season=season, team=named, record=record, games=games)


# -------------------------------------------------------------- schedule (EVENTS-014)

FINAL = "final"
SCHEDULED = "scheduled"


@dataclass(frozen=True)
class ScheduleGame:
    """One game of a season's schedule: a stored game (`final`, its fields
    and score) or a ScheduledGame row not yet played (`scheduled`, no
    game_id or score, teams None until decided)."""

    nba_game_id: int
    status: str
    game_id: int | None
    date: datetime
    time_tbd: bool
    game_type: str | None
    label: str | None
    sub_label: str | None
    series_game_number: int | None
    venue: str | None
    home_team: TeamRef | None
    away_team: TeamRef | None
    home_score: int | None
    away_score: int | None


@dataclass(frozen=True)
class Schedule:
    """GET /events/seasons/{season}/schedule."""

    season: str
    games: list[ScheduleGame]


def _date_filters(
    column: SQLColumnExpression[datetime], date_from: date | None, date_to: date | None
) -> list[ColumnElement[bool]]:
    """Inclusive calendar dates on a naive Eastern timestamp, as list_games."""
    found: list[ColumnElement[bool]] = []
    if date_from is not None:
        found.append(column >= datetime.combine(date_from, time.min))
    if date_to is not None:
        found.append(column < datetime.combine(date_to + timedelta(days=1), time.min))
    return found


def season_schedule(
    session: Session,
    season: str,
    *,
    team_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> Schedule | None:
    """A season's played and upcoming games together, by date then
    nba_game_id: every stored game of the season (`final`) and every
    ScheduledGame row of it whose nba_game_id is not a stored game
    (`scheduled`). A game in both is listed once, from the stored game.
    `team_id` keeps that team's home and away games; `date_from`/`date_to`
    are inclusive calendar dates.

    Five queries whatever the season's size or the filters: the teams, the
    season check, the stored games, the unplayed schedule rows and the eras;
    never the box scores. None for an unknown team, or a season with neither a
    stored game nor a schedule row."""
    teams = {team.id: team for team in session.scalars(select(Team))}
    eras = team_eras(session)
    known = session.scalar(
        select(
            or_(
                exists().where(Game.season == season),
                exists().where(ScheduledGame.season == season),
            )
        )
    )

    played_filters = [Game.season == season, *_date_filters(Game.date, date_from, date_to)]
    scheduled_filters = [
        ScheduledGame.season == season,
        ~exists().where(Game.nba_game_id == ScheduledGame.nba_game_id),
        *_date_filters(ScheduledGame.date, date_from, date_to),
    ]
    if team_id is not None:
        played_filters.append(or_(Game.home_team_id == team_id, Game.away_team_id == team_id))
        scheduled_filters.append(
            or_(ScheduledGame.home_team_id == team_id, ScheduledGame.away_team_id == team_id)
        )
    played = session.scalars(select(Game).where(*played_filters)).all()
    scheduled = session.scalars(select(ScheduledGame).where(*scheduled_filters)).all()
    if not known or (team_id is not None and team_id not in teams):
        return None

    def ref(side: int | None) -> TeamRef | None:
        return None if side is None else _team_ref(teams[side], season, eras)

    games = [
        ScheduleGame(
            nba_game_id=game.nba_game_id,
            status=FINAL,
            game_id=game.id,
            date=game.date,
            time_tbd=False,
            game_type=game.game_type,
            label=game.label,
            sub_label=game.sub_label,
            series_game_number=game.series_game_number,
            venue=game.venue,
            home_team=ref(game.home_team_id),
            away_team=ref(game.away_team_id),
            home_score=game.home_score,
            away_score=game.away_score,
        )
        for game in played
    ]
    games.extend(
        ScheduleGame(
            nba_game_id=row.nba_game_id,
            status=SCHEDULED,
            game_id=None,
            date=row.date,
            time_tbd=row.time_tbd,
            game_type=row.game_type,
            label=row.label,
            sub_label=row.sub_label,
            series_game_number=row.series_game_number,
            venue=row.venue,
            home_team=ref(row.home_team_id),
            away_team=ref(row.away_team_id),
            home_score=None,
            away_score=None,
        )
        for row in scheduled
    )
    games.sort(key=lambda item: (item.date, item.nba_game_id))
    return Schedule(season=season, games=games)


# -------------------------------------------------------------- predictions (EVENTS-023)
#
# predictions/' reads (ADR 0037), so predictions/ never imports
# app.events.models: a game's result or current tip-off, the coming games
# and the played history. Every `date` is the stored naive US Eastern time;
# every `starts_at` is that time as an aware UTC instant (eastern_instant).

EASTERN = ZoneInfo("America/New_York")


def eastern_instant(naive: datetime) -> datetime:
    """A stored naive US Eastern wall time as an aware UTC instant. fold=0:
    an ambiguous November time reads as the first (daylight) one; no game
    starts in either switch's hour."""
    if naive.tzinfo is not None:
        raise ValueError("expected a naive US Eastern datetime")
    return naive.replace(tzinfo=EASTERN, fold=0).astimezone(UTC)


def _eastern_wall_time(instant: datetime) -> datetime:
    """An aware instant as naive US Eastern, to compare with a stored date."""
    if instant.tzinfo is None:
        raise ValueError("expected an aware datetime")
    return instant.astimezone(EASTERN).replace(tzinfo=None)


_SEASON_FORMAT = re.compile(r"[0-9]{4}-[0-9]{2}")


def _require_season(season: str) -> None:
    """A "YYYY-YY" season whose years follow each other, or ValueError."""
    if not _SEASON_FORMAT.fullmatch(season) or season_label(int(season[:4])) != season:
        raise ValueError(f"season {season!r} is not 'YYYY-YY' with consecutive years")


@dataclass(frozen=True)
class FinalOutcome:
    """A completed stored game: its result."""

    nba_game_id: int
    season: str
    game_type: str | None
    date: datetime
    starts_at: datetime
    home_team: TeamRef
    away_team: TeamRef
    home_score: int
    away_score: int


@dataclass(frozen=True)
class ScheduledOutcome:
    """A schedule row with no completed stored game: its current tip-off.
    A team is None while undecided."""

    nba_game_id: int
    season: str
    game_type: str
    date: datetime
    starts_at: datetime
    time_tbd: bool
    home_team: TeamRef | None
    away_team: TeamRef | None


GameOutcome = FinalOutcome | ScheduledOutcome


@dataclass(frozen=True)
class UpcomingGame:
    """An unplayed schedule row with both teams decided."""

    nba_game_id: int
    season: str
    date: datetime
    time_tbd: bool
    game_type: str
    starts_at: datetime
    home_team_id: int
    away_team_id: int


@dataclass(frozen=True)
class FinalGame:
    """A completed stored game, with bare team ids (the Elo replay's keys)."""

    nba_game_id: int
    season: str
    date: datetime
    game_type: str | None
    starts_at: datetime
    home_team_id: int
    away_team_id: int
    home_score: int
    away_score: int


def game_outcomes(session: Session, nba_game_ids: Collection[int]) -> dict[int, GameOutcome]:
    """Outcomes keyed by nba_game_id: a completed stored game is final (it
    wins over a schedule row, as in season_schedule), else a schedule row is
    scheduled, else the id is absent. Two queries whatever the number of
    ids (the completed games, then the remaining schedule rows, each with
    its teams), plus the eras once a team is named; none for none."""
    if not nba_game_ids:
        return {}

    home, away = aliased(Team), aliased(Team)
    played = session.execute(
        select(Game, home, away)
        .join(home, home.id == Game.home_team_id)
        .join(away, away.id == Game.away_team_id)
        .where(Game.nba_game_id.in_(nba_game_ids), Game.completed)
    ).all()
    eras = team_eras(session)
    outcomes: dict[int, GameOutcome] = {
        game.nba_game_id: FinalOutcome(
            nba_game_id=game.nba_game_id,
            season=game.season,
            game_type=game.game_type,
            date=game.date,
            starts_at=eastern_instant(game.date),
            home_team=_team_ref(home_team, game.season, eras),
            away_team=_team_ref(away_team, game.season, eras),
            home_score=game.home_score,
            away_score=game.away_score,
        )
        for game, home_team, away_team in played
    }

    # Runs even when every id was final, so the count stays two.
    remaining = set(nba_game_ids) - outcomes.keys()
    home, away = aliased(Team), aliased(Team)
    scheduled = session.execute(
        select(ScheduledGame, home, away)
        .outerjoin(home, home.id == ScheduledGame.home_team_id)
        .outerjoin(away, away.id == ScheduledGame.away_team_id)
        .where(ScheduledGame.nba_game_id.in_(remaining))
    ).all()
    for row, home_team, away_team in scheduled:
        outcomes[row.nba_game_id] = ScheduledOutcome(
            nba_game_id=row.nba_game_id,
            season=row.season,
            game_type=row.game_type,
            date=row.date,
            starts_at=eastern_instant(row.date),
            time_tbd=row.time_tbd,
            home_team=None if home_team is None else _team_ref(home_team, row.season, eras),
            away_team=None if away_team is None else _team_ref(away_team, row.season, eras),
        )
    return outcomes


def upcoming_games(session: Session, start: datetime, end: datetime) -> list[UpcomingGame]:
    """The schedule rows that are not stored games and have both teams
    decided, whose starts_at is in [start, end), by starts_at then
    nba_game_id. start and end are aware, in any zone. One query."""
    rows = session.scalars(
        select(ScheduledGame)
        .where(
            ScheduledGame.date >= _eastern_wall_time(start),
            ScheduledGame.date < _eastern_wall_time(end),
            ScheduledGame.home_team_id.is_not(None),
            ScheduledGame.away_team_id.is_not(None),
            ~exists().where(Game.nba_game_id == ScheduledGame.nba_game_id),
        )
        .order_by(ScheduledGame.date, ScheduledGame.nba_game_id)
    ).all()
    games: list[UpcomingGame] = []
    for row in rows:
        assert row.home_team_id is not None and row.away_team_id is not None  # the WHERE above
        games.append(
            UpcomingGame(
                nba_game_id=row.nba_game_id,
                season=row.season,
                date=row.date,
                time_tbd=row.time_tbd,
                game_type=row.game_type,
                starts_at=eastern_instant(row.date),
                home_team_id=row.home_team_id,
                away_team_id=row.away_team_id,
            )
        )
    return games


def final_games(session: Session, from_season: str) -> list[FinalGame]:
    """Every completed game of from_season or a later season, by date then
    nba_game_id. One query; "YYYY-YY" compares as text in season order."""
    _require_season(from_season)
    rows = session.scalars(
        select(Game)
        .where(Game.season >= from_season, Game.completed)
        .order_by(Game.date, Game.nba_game_id)
    ).all()
    return [
        FinalGame(
            nba_game_id=game.nba_game_id,
            season=game.season,
            date=game.date,
            game_type=game.game_type,
            starts_at=eastern_instant(game.date),
            home_team_id=game.home_team_id,
            away_team_id=game.away_team_id,
            home_score=game.home_score,
            away_score=game.away_score,
        )
        for game in rows
    ]


# -------------------------------------------------------------- attachments
#
# EVENTS-009. posts/' sports-data attachments: `game_final` (a game id),
# `player_game` (a player_game_stats id) and `player_career` (a player id
# and a scope, computed live). Create validates one target with a precise
# refusal (app.events.errors); reads take previews in batches and leave out
# an id with no row, so one odd target never fails a page.

# A career attachment's scopes: the game types a career line counts.
CAREER_SCOPES: tuple[str, ...] = LINE_GAME_TYPES


@dataclass(frozen=True)
class GameFinalPreview:
    """A `game_final` attachment's preview: the game and its final score."""

    game_id: int
    date: datetime
    season: str
    game_type: str | None
    label: str | None
    sub_label: str | None
    series_game_number: int | None
    home_team: TeamRef
    away_team: TeamRef
    home_score: int
    away_score: int
    home_line_score: list[int] | None
    away_line_score: list[int] | None


@dataclass(frozen=True)
class PlayerGamePreview:
    """A `player_game` attachment's preview: one box-score line and its
    game, from the player's side. A DNP line is as stored: no minutes, its
    reason, zeros."""

    line_id: int
    game_id: int
    player_id: int
    first_name: str | None
    last_name: str | None
    team: TeamRef
    opponent: TeamRef
    is_home: bool
    team_score: int
    opponent_score: int
    date: datetime
    season: str
    game_type: str | None
    label: str | None
    starter: bool
    seconds_played: int | None
    points: int
    rebounds: int
    assists: int
    steals: int
    blocks: int
    turnovers: int
    field_goals_made: int
    field_goals_attempted: int
    field_goal_pct: float | None
    three_pointers_made: int
    three_pointers_attempted: int
    three_point_pct: float | None
    free_throws_made: int
    free_throws_attempted: int
    free_throw_pct: float | None
    plus_minus: int | None
    dnp_reason: str | None


# The box-score figures a line preview carries: every counting stat and
# percentage but the rebound split and fouls.
_PLAYER_GAME_STATS: tuple[str, ...] = tuple(
    stat
    for stat in (*_COUNTING_STATS, *_PCTS)
    if stat not in ("offensive_rebounds", "defensive_rebounds", "personal_fouls")
)

# The StatLine figures a career preview carries.
_CAREER_FIGURES: tuple[str, ...] = (
    "games_played",
    "points_per_game",
    "rebounds_per_game",
    "assists_per_game",
    "minutes_per_game",
    *_PCTS,
)


@dataclass(frozen=True)
class PlayerCareerPreview:
    """A `player_career` attachment's preview: the player and the career
    line of one scope, player_detail's career_regular or career_playoffs."""

    player_id: int
    first_name: str | None
    last_name: str | None
    position: str | None
    first_season: str | None
    last_season: str | None
    scope: str
    games_played: int
    points_per_game: float | None
    rebounds_per_game: float | None
    assists_per_game: float | None
    minutes_per_game: float | None
    field_goal_pct: float | None
    three_point_pct: float | None
    free_throw_pct: float | None


def validate_game_final(session: Session, game_id: int) -> None:
    """A `game_final` target must be a completed game."""
    game = session.get(Game, game_id)
    if game is None:
        raise LinkTargetNotFoundError(f"no game {game_id}")
    if not game.completed:
        raise GameNotCompletedError(f"game {game_id} has no result")


def validate_player_game(session: Session, line_id: int) -> None:
    """A `player_game` target must be a played line (zero seconds counts)."""
    line = session.get(PlayerGameStats, line_id)
    if line is None:
        raise LinkTargetNotFoundError(f"no box-score line {line_id}")
    if not line.played:
        raise PlayerDidNotPlayError(f"box-score line {line_id} did not play")


def validate_player_career(session: Session, player_id: int, scope: str) -> None:
    """A `player_career` target must be a player with a played row in a game
    of `scope`'s type, player_detail's counting rule. A scope outside
    CAREER_SCOPES is a plain ValueError: the request is wrong, not the
    target, so it is checked before any query."""
    if scope not in CAREER_SCOPES:
        raise ValueError(f"unknown career scope {scope!r}")
    if session.get(Player, player_id) is None:
        raise LinkTargetNotFoundError(f"no player {player_id}")
    has_games = session.scalar(
        select(
            exists().where(
                PlayerGameStats.player_id == player_id,
                PlayerGameStats.played,
                Game.id == PlayerGameStats.game_id,
                Game.game_type == scope,
            )
        )
    )
    if not has_games:
        raise NoGamesInScopeError(f"player {player_id} has no {scope} game")


def game_final_previews(session: Session, game_ids: Collection[int]) -> dict[int, GameFinalPreview]:
    """Previews keyed by game id; an unknown id is absent. Two queries
    whatever the number of ids (the games with both teams, the eras), none
    for none."""
    if not game_ids:
        return {}

    home, away = aliased(Team), aliased(Team)
    rows = session.execute(
        select(Game, home, away)
        .join(home, home.id == Game.home_team_id)
        .join(away, away.id == Game.away_team_id)
        .where(Game.id.in_(game_ids))
    ).tuples()
    eras = team_eras(session)
    return {
        game.id: GameFinalPreview(
            game_id=game.id,
            date=game.date,
            season=game.season,
            game_type=game.game_type,
            label=game.label,
            sub_label=game.sub_label,
            series_game_number=game.series_game_number,
            home_team=_team_ref(home_team, game.season, eras),
            away_team=_team_ref(away_team, game.season, eras),
            home_score=game.home_score,
            away_score=game.away_score,
            home_line_score=game.home_line_score,
            away_line_score=game.away_line_score,
        )
        for game, home_team, away_team in rows
    }


def player_game_previews(
    session: Session, line_ids: Collection[int]
) -> dict[int, PlayerGamePreview]:
    """Previews keyed by line id; an unknown id is absent, a DNP line is
    returned as stored. Two queries whatever the number of ids (the lines with
    their game, player and both teams, the eras), none for none."""
    if not line_ids:
        return {}

    team, opponent = aliased(Team), aliased(Team)
    is_home = Game.home_team_id == PlayerGameStats.team_id
    rows = session.execute(
        select(PlayerGameStats, Game, Player, team, opponent)
        .join(Game, Game.id == PlayerGameStats.game_id)
        .join(Player, Player.id == PlayerGameStats.player_id)
        .join(team, team.id == PlayerGameStats.team_id)
        .join(
            opponent,
            opponent.id == case((is_home, Game.away_team_id), else_=Game.home_team_id),
        )
        .where(PlayerGameStats.id.in_(line_ids))
    ).tuples()

    previews: dict[int, PlayerGamePreview] = {}
    eras = team_eras(session)
    for line, game, player, own, other in rows:
        home = game.home_team_id == line.team_id
        shooting = _shooting([line])
        previews[line.id] = PlayerGamePreview(
            **{stat: getattr(shooting, stat) for stat in _PLAYER_GAME_STATS},
            line_id=line.id,
            game_id=game.id,
            player_id=player.id,
            first_name=player.first_name,
            last_name=player.last_name,
            team=_team_ref(own, game.season, eras),
            opponent=_team_ref(other, game.season, eras),
            is_home=home,
            team_score=game.home_score if home else game.away_score,
            opponent_score=game.away_score if home else game.home_score,
            date=game.date,
            season=game.season,
            game_type=game.game_type,
            label=game.label,
            starter=line.starter,
            seconds_played=line.seconds_played,
            plus_minus=line.plus_minus,
            dnp_reason=line.dnp_reason,
        )
    return previews


def player_career_previews(
    session: Session, keys: Collection[tuple[int, str]]
) -> dict[tuple[int, str], PlayerCareerPreview]:
    """Previews keyed by (player_id, scope); an unknown player, or a scope
    outside CAREER_SCOPES, is absent. The figures are player_detail's career
    line by construction (_line_columns, _stat_line, played rows of
    LINE_GAME_TYPES games only); a scope with no games is _NO_GAMES' null
    averages. Two queries whatever the number of keys: the players, then one
    GROUP BY player and game type over all of them; none for none."""
    wanted = [key for key in keys if key[1] in CAREER_SCOPES]
    if not wanted:
        return {}

    players = {
        player.id: player
        for player in session.scalars(
            select(Player).where(Player.id.in_({player_id for player_id, _ in wanted}))
        )
    }
    if not players:
        return {}

    lines = {
        (row.player_id, row.game_type): _stat_line(
            _line_values(row._mapping), _line_plus_minus(row._mapping)
        )
        for row in session.execute(
            select(PlayerGameStats.player_id, Game.game_type, *_line_columns())
            .join(Game, Game.id == PlayerGameStats.game_id)
            .where(
                PlayerGameStats.player_id.in_(players),
                PlayerGameStats.played,
                Game.game_type.in_(LINE_GAME_TYPES),
            )
            .group_by(PlayerGameStats.player_id, Game.game_type)
        )
    }

    previews: dict[tuple[int, str], PlayerCareerPreview] = {}
    for player_id, scope in wanted:
        player = players.get(player_id)
        if player is None:
            continue
        line = lines.get((player_id, scope)) or _stat_line(_NO_GAMES, None)
        previews[(player_id, scope)] = PlayerCareerPreview(
            **{figure: getattr(line, figure) for figure in _CAREER_FIGURES},
            player_id=player.id,
            first_name=player.first_name,
            last_name=player.last_name,
            position=player.position,
            first_season=player.first_season,
            last_season=player.last_season,
            scope=scope,
        )
    return previews


@dataclass(frozen=True, slots=True)
class RatingLine:
    """One played line of a game for the Fanwire Rating (`app.ratings`):
    who, for which team, how long, and the box-score counts. `plus_minus` is
    None before 1996-97 (not recorded); the rating uses it only to fit."""

    player_id: int
    team_id: int
    seconds: int
    fgm: int
    fga: int
    tpm: int
    tpa: int
    ftm: int
    fta: int
    oreb: int
    dreb: int
    ast: int
    stl: int
    blk: int
    tov: int
    pf: int
    pts: int
    plus_minus: int | None


@dataclass(frozen=True, slots=True)
class RatingGame:
    """A completed game with its played lines, the unit `app.ratings` replays."""

    id: int
    nba_game_id: int
    date: datetime
    season: str
    game_type: str | None
    home_team_id: int
    away_team_id: int
    home_score: int
    away_score: int
    lines: tuple[RatingLine, ...]


def rating_games(session: Session, from_season: str) -> list[RatingGame]:
    """Every completed game of `from_season` or later that has a played line
    (a line with seconds), by (date, nba_game_id), each with its played
    lines. Two statements whatever the number of games. The only way
    `app.ratings` reads games (0x0A-ratings.md). A season that isn't
    `YYYY-YY` with consecutive years is `ValueError`."""
    _require_season(from_season)
    played = (
        PlayerGameStats.seconds_played.is_not(None),
        PlayerGameStats.seconds_played > 0,
    )
    games = (
        session.execute(
            select(Game)
            .where(Game.completed, Game.season >= from_season)
            .where(exists().where(PlayerGameStats.game_id == Game.id, *played))
            .order_by(Game.date, Game.nba_game_id)
        )
        .scalars()
        .all()
    )
    lines: dict[int, list[RatingLine]] = {}
    rows = session.execute(
        select(
            PlayerGameStats.game_id,
            PlayerGameStats.player_id,
            PlayerGameStats.team_id,
            PlayerGameStats.seconds_played,
            PlayerGameStats.field_goals_made,
            PlayerGameStats.field_goals_attempted,
            PlayerGameStats.three_pointers_made,
            PlayerGameStats.three_pointers_attempted,
            PlayerGameStats.free_throws_made,
            PlayerGameStats.free_throws_attempted,
            PlayerGameStats.offensive_rebounds,
            PlayerGameStats.defensive_rebounds,
            PlayerGameStats.assists,
            PlayerGameStats.steals,
            PlayerGameStats.blocks,
            PlayerGameStats.turnovers,
            PlayerGameStats.personal_fouls,
            PlayerGameStats.points,
            PlayerGameStats.plus_minus,
        )
        .join(Game, Game.id == PlayerGameStats.game_id)
        .where(Game.completed, Game.season >= from_season, *played)
        .order_by(PlayerGameStats.game_id, PlayerGameStats.player_id)
        # Avoid buffering the full history twice while building RatingLine objects.
        .execution_options(yield_per=5000)
    )
    for game_id, *values in rows:
        lines.setdefault(game_id, []).append(RatingLine(*values))
    return [
        RatingGame(
            id=game.id,
            nba_game_id=game.nba_game_id,
            date=game.date,
            season=game.season,
            game_type=game.game_type,
            home_team_id=game.home_team_id,
            away_team_id=game.away_team_id,
            home_score=game.home_score,
            away_score=game.away_score,
            lines=tuple(lines[game.id]),
        )
        for game in games
    ]


def player_names(session: Session, player_ids: Collection[int]) -> dict[int, str]:
    """Each known player's display name, "First Last", for the given ids. A
    player with no name, and an unknown id, are absent. One statement, none
    for no ids."""
    if not player_ids:
        return {}
    rows = session.execute(
        select(Player.id, Player.first_name, Player.last_name).where(Player.id.in_(player_ids))
    )
    names = {}
    for player_id, first, last in rows:
        name = " ".join(part for part in (first, last) if part)
        if name:
            names[player_id] = name
    return names

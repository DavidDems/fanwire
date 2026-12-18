"""SQLAlchemy 2.0 declarative models for events/: Team, TeamEra (a franchise's identity
by season, EVENTS-026), Game, Player and
PlayerGameStats (the box score), and the records library's two aggregate
tables, PlayerSeasonTotals and TeamGameTotals (EVENTS-012), and
ScheduledGame, a season's published schedule (EVENTS-014).

Schema and rationale: wiki/CodeContext/Modules/0x02a-events-schema.md.
Every table uses a bigint identity primary key, never UUID, per
wiki/CodeContext/Modules/0x00-architecture.md "Cross-cutting conventions".

`Team` is seeded up front; `Game` FKs into it. There is no auto-create path
for an unrecognized team or player -- see wiki/CodeContext/Modules/
0x00-architecture.md "Data seeding order" and app.events.errors.

Every row is keyed by nba.com's id (`nba_team_id`/`nba_game_id`/
`nba_person_id`, from the NBA dataset loader, app.events.nba_history):
required and unique, the one source-of-truth key for sports data.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    case,
    func,
    literal_column,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.elements import ColumnElement

from app.db import Base

# The dataset's label on every Finals game (tests/fixtures/nba_data/Games.csv).
FINALS_LABEL = "NBA Finals"


class Team(Base):
    """NBA team reference data. One row per team, effectively static. No FKs
    out of Team; Game FKs into it."""

    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    # nba.com TEAM_IDs (1610612737...) exceed a 32-bit int, hence BigInteger.
    nba_team_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    abbreviation: Mapped[str] = mapped_column(Text, nullable=False)
    conference: Mapped[str] = mapped_column(Text, nullable=False)
    division: Mapped[str] = mapped_column(Text, nullable=False)
    logo_url: Mapped[str | None] = mapped_column(Text, nullable=True)


class TeamEra(Base):
    """A franchise's identity over a run of seasons (EVENTS-026): its name,
    abbreviation, conference and division as they were. League reference
    data kept equal to app.events.franchises.FRANCHISE_ERAS by
    `sync_team_eras`. `last_season` is null for the current era; seasons are
    "YYYY-YY" labels, which order as the seasons do."""

    __tablename__ = "team_eras"
    __table_args__ = (UniqueConstraint("team_id", "first_season"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    team_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False
    )
    first_season: Mapped[str] = mapped_column(Text, nullable=False)
    last_season: Mapped[str | None] = mapped_column(Text, nullable=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    # The dataset's hometeamName/awayteamName spelling, e.g. "SuperSonics".
    nickname: Mapped[str] = mapped_column(Text, nullable=False)
    abbreviation: Mapped[str] = mapped_column(Text, nullable=False)
    conference: Mapped[str] = mapped_column(Text, nullable=False)
    division: Mapped[str] = mapped_column(Text, nullable=False)


class Game(Base):
    """An imported NBA game result. Its box score is PlayerGameStats."""

    __tablename__ = "games"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    nba_game_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    home_team_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("teams.id"), nullable=False)
    away_team_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("teams.id"), nullable=False)
    date: Mapped[datetime] = mapped_column(nullable=False)
    # e.g. "2025-26" — settled format, see wiki/CodeContext/Modules/0x02-events.md.
    season: Mapped[str] = mapped_column(Text, nullable=False)
    home_score: Mapped[int] = mapped_column(nullable=False)
    away_score: Mapped[int] = mapped_column(nullable=False)
    venue: Mapped[str | None] = mapped_column(Text, nullable=True)
    # "regular" / "cup-final" / "play-in" / "playoffs", set by the NBA
    # dataset loader (app.events.nba_history) from the nba.com game id
    # prefix. Nullable because a game type is never invented for a row that
    # came without one.
    game_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    # The dataset's display labels as written: "NBA Finals" / "Game 5",
    # "Emirates NBA Cup" / "East Group B". Null when the source leaves them blank.
    label: Mapped[str | None] = mapped_column(Text, nullable=True)
    sub_label: Mapped[str | None] = mapped_column(Text, nullable=True)
    # A playoff series' game number (1-7); null outside a series.
    series_game_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Points per period: four quarters, then overtimes. The source gives the
    # first and second overtime and all overtimes together, so a third
    # overtime and any later are one figure (all - first - second). Null when
    # the source has no team line for the game.
    home_line_score: Mapped[list[int] | None] = mapped_column(ARRAY(Integer), nullable=True)
    away_line_score: Mapped[list[int] | None] = mapped_column(ARRAY(Integer), nullable=True)

    @hybrid_property
    def completed(self) -> bool:
        """Whether the game has a result: any score at all. The loader's rule
        (0x02-events.md): a 0-0 game has no score."""
        return self.home_score + self.away_score > 0

    @completed.inplace.expression
    @classmethod
    def _completed_expression(cls) -> ColumnElement[bool]:
        return cls.home_score + cls.away_score > 0


class Player(Base):
    """An NBA player, keyed by nba.com's personId. Attributes are as the
    dataset's Players.csv gives them; one the file leaves blank is null."""

    __tablename__ = "players"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    nba_person_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    first_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    birth_date: Mapped[date | None] = mapped_column(nullable=True)
    height_inches: Mapped[int | None] = mapped_column(Integer, nullable=True)
    weight_lbs: Mapped[int | None] = mapped_column(Integer, nullable=True)
    country: Mapped[str | None] = mapped_column(Text, nullable=True)
    school: Mapped[str | None] = mapped_column(Text, nullable=True)
    jersey: Mapped[str | None] = mapped_column(Text, nullable=True)
    # "G", "F", "C" or a combination in that order ("G-F", "F-C").
    position: Mapped[str | None] = mapped_column(Text, nullable=True)
    draft_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    draft_round: Mapped[int | None] = mapped_column(Integer, nullable=True)
    draft_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # "YYYY-YY", like Game.season.
    first_season: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_season: Mapped[str | None] = mapped_column(Text, nullable=True)


class PlayerGameStats(Base):
    """One player's line in one game's box score. A player who did not play
    has no minutes (`seconds_played` null), the source's reason and zeros.
    Percentages are not stored: they are computed from made and attempted."""

    __tablename__ = "player_game_stats"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    game_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("games.id"), nullable=False)
    player_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("players.id"), nullable=False)
    team_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("teams.id"), nullable=False)
    starter: Mapped[bool] = mapped_column(nullable=False)
    # "G", "F" or "C" for a starter; null for the bench.
    starting_position: Mapped[str | None] = mapped_column(Text, nullable=True)
    seconds_played: Mapped[int | None] = mapped_column(Integer, nullable=True)
    field_goals_made: Mapped[int] = mapped_column(Integer, nullable=False)
    field_goals_attempted: Mapped[int] = mapped_column(Integer, nullable=False)
    three_pointers_made: Mapped[int] = mapped_column(Integer, nullable=False)
    three_pointers_attempted: Mapped[int] = mapped_column(Integer, nullable=False)
    free_throws_made: Mapped[int] = mapped_column(Integer, nullable=False)
    free_throws_attempted: Mapped[int] = mapped_column(Integer, nullable=False)
    offensive_rebounds: Mapped[int] = mapped_column(Integer, nullable=False)
    defensive_rebounds: Mapped[int] = mapped_column(Integer, nullable=False)
    rebounds: Mapped[int] = mapped_column(Integer, nullable=False)
    assists: Mapped[int] = mapped_column(Integer, nullable=False)
    steals: Mapped[int] = mapped_column(Integer, nullable=False)
    blocks: Mapped[int] = mapped_column(Integer, nullable=False)
    turnovers: Mapped[int] = mapped_column(Integer, nullable=False)
    personal_fouls: Mapped[int] = mapped_column(Integer, nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    plus_minus: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dnp_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        # Box-score reads go by game; this constraint's index serves them.
        UniqueConstraint("game_id", "player_id", name="uq_player_game_stats_game_player"),
        # Career and game-log reads go by player.
        Index("ix_player_game_stats_player_id", "player_id"),
    )

    @hybrid_property
    def played(self) -> bool:
        """Whether the player got on the court: the row has minutes."""
        return self.seconds_played is not None

    @played.inplace.expression
    @classmethod
    def _played_expression(cls) -> ColumnElement[bool]:
        return cls.seconds_played.is_not(None)


# The box-score stats a triple-double counts: 10 or more in at least three.
TRIPLE_DOUBLE_STATS: tuple[str, ...] = ("points", "rebounds", "assists", "steals", "blocks")


def _inline(value: int) -> ColumnElement[int]:
    """A constant written into the SQL, not bound: a partial index's
    predicate only applies to a query that spells it the same way, and a
    bound parameter's type is the driver's to choose."""
    return literal_column(str(value), Integer)


# The one spelling of "this line is a triple-double", shared by the partial
# index below and the record that counts them (app.events.records); the
# migration that creates the index writes the same expression out.
TRIPLE_DOUBLE: ColumnElement[bool] = sum(
    (
        case((getattr(PlayerGameStats, stat) >= _inline(10), _inline(1)), else_=_inline(0))
        for stat in TRIPLE_DOUBLE_STATS
    ),
    start=_inline(0),
) >= _inline(3)

# EVENTS-010's records indexes (app.events.records), so each record's top of
# list and holder are index scans on the full load. Declared here, after the
# classes, because their keys and predicates are expressions over the
# mapped columns; the migration creates the same eight.
Index(
    "ix_player_game_stats_points_played",
    PlayerGameStats.points,
    postgresql_where=PlayerGameStats.played,
)
Index(
    "ix_player_game_stats_rebounds_played",
    PlayerGameStats.rebounds,
    postgresql_where=PlayerGameStats.played,
)
Index(
    "ix_player_game_stats_assists_played",
    PlayerGameStats.assists,
    postgresql_where=PlayerGameStats.played,
)
Index(
    "ix_player_game_stats_three_pointers_made_played",
    PlayerGameStats.three_pointers_made,
    postgresql_where=PlayerGameStats.played,
)
Index(
    "ix_player_game_stats_triple_doubles",
    PlayerGameStats.player_id,
    PlayerGameStats.game_id,
    postgresql_where=PlayerGameStats.played & TRIPLE_DOUBLE,
)
# Whole minutes on the court (integer division): the one spelling shared by
# player-minutes-game (app.events.records) and the index below that serves it.
MINUTES_PLAYED: ColumnElement[int | None] = PlayerGameStats.seconds_played // _inline(60)

# EVENTS-012: the single-game player lists measured over 300 ms on the perf
# profile, each served the way the four above are; the migration
# (a8d3e5f1c2b7) creates the same eight.
for _stat in (
    "free_throws_made",
    "blocks",
    "defensive_rebounds",
    "steals",
    "offensive_rebounds",
    "field_goals_made",
):
    Index(
        f"ix_player_game_stats_{_stat}_played",
        getattr(PlayerGameStats, _stat),
        postgresql_where=PlayerGameStats.played,
    )
# EVENTS-025: plus-minus may be null (not recorded), which its list leaves out.
Index(
    "ix_player_game_stats_plus_minus_played",
    PlayerGameStats.plus_minus,
    postgresql_where=PlayerGameStats.played & PlayerGameStats.plus_minus.is_not(None),
)
Index(
    "ix_player_game_stats_minutes_played",
    MINUTES_PLAYED,
    postgresql_where=PlayerGameStats.played,
)
Index("ix_games_margin", func.abs(Game.home_score - Game.away_score))
Index(
    "ix_games_nba_finals",
    Game.season,
    postgresql_where=(Game.game_type == "playoffs") & (Game.label == FINALS_LABEL),
)
Index("ix_games_season", Game.season)
Index("ix_games_completed_date", func.date(Game.date), postgresql_where=Game.completed)


# EVENTS-012's two aggregate tables, the records library's season, career and
# team-game reads (app.events.records). Derived data only: written by one
# function, app.events.record_totals.rebuild_record_totals, which replaces
# both tables' contents from games and player_game_stats in the caller's
# transaction, and called by every path that writes games or box scores.
# No foreign keys (a cache of other rows, and nothing may block deleting a
# team or game) and no index but the primary key: each read scans one table
# of a few thousand to ~60,000 narrow rows.


class PlayerSeasonTotals(Base):
    """One row per player, season and game type (`regular` or `playoffs`)
    with at least one played line: the sums of those lines. A player traded
    mid-season has one row, summed across teams; `team_id` is the team of
    their last played game of that season and type (by date, then game)."""

    __tablename__ = "player_season_totals"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    player_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    season: Mapped[str] = mapped_column(Text, nullable=False)
    game_type: Mapped[str] = mapped_column(Text, nullable=False)
    team_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    games: Mapped[int] = mapped_column(Integer, nullable=False)
    seconds_played: Mapped[int] = mapped_column(Integer, nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    rebounds: Mapped[int] = mapped_column(Integer, nullable=False)
    offensive_rebounds: Mapped[int] = mapped_column(Integer, nullable=False)
    defensive_rebounds: Mapped[int] = mapped_column(Integer, nullable=False)
    assists: Mapped[int] = mapped_column(Integer, nullable=False)
    steals: Mapped[int] = mapped_column(Integer, nullable=False)
    blocks: Mapped[int] = mapped_column(Integer, nullable=False)
    turnovers: Mapped[int] = mapped_column(Integer, nullable=False)
    field_goals_made: Mapped[int] = mapped_column(Integer, nullable=False)
    field_goals_attempted: Mapped[int] = mapped_column(Integer, nullable=False)
    three_pointers_made: Mapped[int] = mapped_column(Integer, nullable=False)
    three_pointers_attempted: Mapped[int] = mapped_column(Integer, nullable=False)
    free_throws_made: Mapped[int] = mapped_column(Integer, nullable=False)
    free_throws_attempted: Mapped[int] = mapped_column(Integer, nullable=False)
    double_doubles: Mapped[int] = mapped_column(Integer, nullable=False)
    triple_doubles: Mapped[int] = mapped_column(Integer, nullable=False)


class TeamGameTotals(Base):
    """One row per team per completed `regular` or `playoffs` game: its
    score, its opponent's, the result, `streak` (how many games in a row,
    this one included, the team has had this result within the season and
    game type, by date) and the sums of its box-score lines, null when the
    game has no box score for the team."""

    __tablename__ = "team_game_totals"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    game_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    team_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    opponent_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    season: Mapped[str] = mapped_column(Text, nullable=False)
    date: Mapped[datetime] = mapped_column(nullable=False)
    game_type: Mapped[str] = mapped_column(Text, nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    opponent_score: Mapped[int] = mapped_column(Integer, nullable=False)
    won: Mapped[bool] = mapped_column(nullable=False)
    streak: Mapped[int] = mapped_column(Integer, nullable=False)
    field_goals_made: Mapped[int | None] = mapped_column(Integer, nullable=True)
    field_goals_attempted: Mapped[int | None] = mapped_column(Integer, nullable=True)
    three_pointers_made: Mapped[int | None] = mapped_column(Integer, nullable=True)
    three_pointers_attempted: Mapped[int | None] = mapped_column(Integer, nullable=True)
    free_throws_made: Mapped[int | None] = mapped_column(Integer, nullable=True)
    free_throws_attempted: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rebounds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    assists: Mapped[int | None] = mapped_column(Integer, nullable=True)
    steals: Mapped[int | None] = mapped_column(Integer, nullable=True)
    blocks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    turnovers: Mapped[int | None] = mapped_column(Integer, nullable=True)


class ScheduledGame(Base):
    """One game of a season's published schedule (EVENTS-014), as the
    dataset's LeagueSchedule<YY>_<YY>.csv has it, played or not. Loaded by
    app.events.schedule inside load_nba_history's transaction, which
    replaces a season's rows as a whole on each load that reads its file.

    A table of its own, not unplayed rows in `games`: every existing read
    (standings, team seasons, leaders, records, search, posts' attachments)
    sees a game only once it is played and stored there. Only
    GET /events/seasons/{season}/schedule reads this table. Nothing
    references it, which is what makes replacing a season's rows safe."""

    __tablename__ = "scheduled_games"
    __table_args__ = (Index("ix_scheduled_games_season_date", "season", "date"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    nba_game_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    season: Mapped[str] = mapped_column(Text, nullable=False)
    # US Eastern, naive, as the file writes it (like Game.date). Midnight is
    # the source's "start time not set yet": `time_tbd`.
    date: Mapped[datetime] = mapped_column(nullable=False)
    time_tbd: Mapped[bool] = mapped_column(nullable=False)
    # "regular" / "cup-final" / "play-in" / "playoffs", Game.game_type's rule.
    game_type: Mapped[str] = mapped_column(Text, nullable=False)
    label: Mapped[str | None] = mapped_column(Text, nullable=True)
    sub_label: Mapped[str | None] = mapped_column(Text, nullable=True)
    venue: Mapped[str | None] = mapped_column(Text, nullable=True)
    series_game_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Null: the team is not decided yet (NBA Cup knockout games, the final).
    home_team_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("teams.id"), nullable=True
    )
    away_team_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("teams.id"), nullable=True
    )

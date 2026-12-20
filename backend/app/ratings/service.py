"""Store the Fanwire Rating: one replay, three tables, written only where changed.

`refresh_ratings` replays every game from 1979-80 with the fitted constants
(`app.ratings.replay`), compares the result with the stored rows and writes the
difference: changed rows updated, missing rows inserted, absent rows deleted.
Each table takes at most three statements whatever its size (arrays are
unnested server-side), so a run costs a fixed number of writes. It never
commits: the predictions batch owns the transaction (0x09-predictions.md).
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.events.service import rating_games
from app.ratings import params as params_module
from app.ratings.models import PlayerRating, PlayerSeasonRating, TeamSeasonRating
from app.ratings.params import RatingParams
from app.ratings.replay import replay
from app.ratings.run import FIRST_RANKED_SEASON, RatingRun

logger = logging.getLogger(__name__)

FIRST_REPLAYED_SEASON = "1979-80"


class RatingsNotFittedError(RuntimeError):
    """The stored constants are the design's starting values, not a fit the
    human approved: nothing is stored or shown from them (ADR 0058 item 4)."""


@dataclass(frozen=True)
class TableCounts:
    inserted: int = 0
    updated: int = 0
    deleted: int = 0
    unchanged: int = 0

    @property
    def changed(self) -> bool:
        return bool(self.inserted or self.updated or self.deleted)

    def describe(self) -> str:
        return f"+{self.inserted} ~{self.updated} -{self.deleted} ={self.unchanged}"


@dataclass(frozen=True)
class RatingsRefreshReport:
    games: int
    players: TableCounts
    player_seasons: TableCounts
    team_seasons: TableCounts
    replay_seconds: float
    write_seconds: float

    @property
    def changed(self) -> bool:
        return self.players.changed or self.player_seasons.changed or self.team_seasons.changed

    def line(self) -> str:
        return (
            f"fanwire-rating: {self.games} games; players {self.players.describe()}, "
            f"player seasons {self.player_seasons.describe()}, "
            f"team seasons {self.team_seasons.describe()}; "
            f"replay {self.replay_seconds:.1f}s, write {self.write_seconds:.1f}s"
        )


def _money(value: float) -> Decimal:
    return Decimal(str(round(value, 2)))


@dataclass(frozen=True)
class _Table:
    """One table's shape for the diff: the natural key, then the columns that
    change, each with its PostgreSQL type for the unnest."""

    name: str
    model: Any
    key: tuple[tuple[str, str], ...]
    values: tuple[tuple[str, str], ...]


_PLAYERS = _Table(
    "player_ratings",
    PlayerRating,
    (("player_id", "bigint"),),
    (
        ("rating", "numeric"),
        ("provisional", "boolean"),
        ("seconds_seen", "integer"),
        ("last_nba_game_id", "bigint"),
        ("last_season", "text"),
        ("peak_rating", "numeric"),
        ("peak_season", "text"),
    ),
)
_PLAYER_SEASONS = _Table(
    "player_season_ratings",
    PlayerSeasonRating,
    (("player_id", "bigint"), ("season", "text")),
    (
        ("team_id", "bigint"),
        ("end_rating", "numeric"),
        ("peak_rating", "numeric"),
        ("seconds", "integer"),
        ("provisional", "boolean"),
    ),
)
_TEAM_SEASONS = _Table(
    "team_season_ratings",
    TeamSeasonRating,
    (("team_id", "bigint"), ("season", "text")),
    (("rating", "numeric"), ("games", "integer")),
)

Row = tuple[Any, ...]


def _desired(run: RatingRun) -> tuple[dict[Row, Row], dict[Row, Row], dict[Row, Row]]:
    """The replay as (players, player seasons, team seasons), each keyed by its
    natural key with the value columns in the tables' order."""
    ranked: dict[int, list[tuple[float, str]]] = {}
    for (player_id, season), rating in run.seasons.items():
        if season >= FIRST_RANKED_SEASON:
            ranked.setdefault(player_id, []).append((rating.peak, season))
    players: dict[Row, Row] = {}
    for player_id, points in run.players.items():
        last = points[-1]
        peak, peak_season = max(ranked[player_id]) if player_id in ranked else (None, None)
        players[(player_id,)] = (
            _money(last.rating),
            last.provisional,
            last.seconds_seen,
            last.nba_game_id,
            last.season,
            None if peak is None else _money(peak),
            peak_season,
        )
    player_seasons = {
        (player_id, season): (
            rating.team_id,
            _money(rating.end),
            _money(rating.peak),
            rating.seconds,
            rating.provisional,
        )
        for (player_id, season), rating in run.seasons.items()
    }
    team_seasons: dict[Row, Row] = {}
    for team_id, team_points in run.teams.items():
        games: dict[str, list[Any]] = {}
        for team_point in team_points:
            games.setdefault(team_point.season, []).append(team_point)
        for season, group in games.items():
            team_seasons[(team_id, season)] = (_money(group[-1].rating), len(group))
    return players, player_seasons, team_seasons


def _existing(session: Session, table: _Table) -> dict[Row, tuple[int, Row]]:
    columns = [getattr(table.model, name) for name, _ in (*table.key, *table.values)]
    rows = session.execute(select(table.model.id, *columns)).all()
    split = len(table.key)
    return {tuple(row[1 : 1 + split]): (row[0], tuple(row[1 + split :])) for row in rows}


def _arrays(types: tuple[tuple[str, str], ...], rows: list[Row]) -> tuple[str, dict[str, Any]]:
    """`unnest(CAST(:a0 AS type[]), ...)` over the rows' columns, and its binds."""
    casts = [f"CAST(:a{index} AS {kind}[])" for index, (_, kind) in enumerate(types)]
    binds = {f"a{index}": [row[index] for row in rows] for index in range(len(types))}
    return ", ".join(casts), binds


def _sync(session: Session, table: _Table, desired: dict[Row, Row]) -> TableCounts:
    existing = _existing(session, table)
    inserts = [key + value for key, value in desired.items() if key not in existing]
    updates = [
        (existing[key][0], *key, *value)
        for key, value in desired.items()
        if key in existing and existing[key][1] != value
    ]
    deletes = [identity for key, (identity, _) in existing.items() if key not in desired]
    columns = (*table.key, *table.values)
    names = ", ".join(name for name, _ in columns)
    if inserts:
        casts, binds = _arrays(columns, inserts)
        session.execute(
            text(f"INSERT INTO {table.name} ({names}) SELECT * FROM unnest({casts})"), binds
        )
    if updates:
        id_and_columns = (("id", "bigint"), *columns)
        casts, binds = _arrays(id_and_columns, updates)
        assignments = ", ".join(f"{name} = v.{name}" for name, _ in table.values)
        aliases = ", ".join(name for name, _ in id_and_columns)
        session.execute(
            text(
                f"UPDATE {table.name} AS t SET {assignments} "
                f"FROM unnest({casts}) AS v({aliases}) WHERE t.id = v.id"
            ),
            binds,
        )
    if deletes:
        session.execute(
            text(f"DELETE FROM {table.name} WHERE id = ANY(CAST(:ids AS bigint[]))"),
            {"ids": deletes},
        )
    return TableCounts(
        inserted=len(inserts),
        updated=len(updates),
        deleted=len(deletes),
        unchanged=len(desired) - len(inserts) - len(updates),
    )


def refresh_ratings(
    session: Session, *, params: RatingParams | None = None
) -> RatingsRefreshReport:
    """Replay every game and make the three tables equal the replay. Without
    `params` it uses the fitted constants and refuses unfitted ones
    (`RatingsNotFittedError`). Does not commit."""
    if params is None:
        if not params_module.FITTED:
            raise RatingsNotFittedError("the Fanwire Rating's constants are not fitted")
        params = params_module.DEFAULT_PARAMS
    started = time.perf_counter()
    games = rating_games(session, FIRST_REPLAYED_SEASON)
    run = replay(games, params, detail=False)
    players, player_seasons, team_seasons = _desired(run)
    replayed = time.perf_counter()
    report = RatingsRefreshReport(
        games=len(games),
        players=_sync(session, _PLAYERS, players),
        player_seasons=_sync(session, _PLAYER_SEASONS, player_seasons),
        team_seasons=_sync(session, _TEAM_SEASONS, team_seasons),
        replay_seconds=replayed - started,
        write_seconds=time.perf_counter() - replayed,
    )
    session.expire_all()
    logger.info("%s", report.line())
    return report

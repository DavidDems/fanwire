"""The output of a replay: plain values, no behaviour beyond holding them."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import NamedTuple

# The first two replayed seasons (1979-80, 1980-81) are burn-in: all-time
# peaks count from this season on.
FIRST_RANKED_SEASON = "1981-82"


class PlayerPoint(NamedTuple):
    """A player's state after one of his games: his rating, the seconds he has
    been seen for, whether that is still provisional, and the game's G."""

    nba_game_id: int
    season: str
    team_id: int
    seconds: int
    rating: float
    seconds_seen: int
    provisional: bool
    g: float


class TeamPoint(NamedTuple):
    """A team's rating after one of its games: the seconds-weighted mean of
    its lineup's ratings after the game."""

    nba_game_id: int
    season: str
    rating: float


@dataclass(frozen=True, slots=True)
class SeasonRating:
    """A player's season: his rating at its end, its peak over it, the seconds
    he played, the team of his last game in it and whether his rating was
    still provisional at its end."""

    end: float
    peak: float
    seconds: int
    team_id: int
    provisional: bool


# A team's game for projected lineups: (date, nba_game_id, ((player, seconds), ...)).
LineupEntry = tuple[datetime, int, tuple[tuple[int, int], ...]]


@dataclass(slots=True)
class RatingRun:
    players: dict[int, list[PlayerPoint]] = field(default_factory=dict)
    teams: dict[int, list[TeamPoint]] = field(default_factory=dict)
    seasons: dict[tuple[int, str], SeasonRating] = field(default_factory=dict)
    lineups: dict[int, list[LineupEntry]] = field(default_factory=dict)

"""The `PredictionModel` Strategy and the plain data it reads and returns.

A model replays completed games into `Ratings` and forecasts an upcoming
game from them. `RatedGame.forecast` is the forecast the model made from the
ratings as they stood before that game, the same code path as `predict`, so
a replay is also the model's walk-forward (out-of-sample) record.

The games are EVENTS-023's dataclasses from `app.events.service`, imported
for typing only: this package never touches the database stack, and never
imports `app.events.models`.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from app.events.service import FinalGame, UpcomingGame


@dataclass(frozen=True)
class Forecast:
    """A model's forecast for one game. `inputs` is JSON-safe (it is stored
    as jsonb): plain floats, ints and None only."""

    home_win_prob: float
    expected_margin: float
    expected_total: float | None
    inputs: Mapping[str, object]


@dataclass(frozen=True)
class TeamRating:
    """A team's rating after its last replayed game, and that game's season."""

    team_id: int
    rating: float
    season: str
    last_nba_game_id: int


@dataclass(frozen=True)
class RatedGame:
    """One replayed game: the ratings before (the ones the forecast used)
    and after it, and the forecast."""

    nba_game_id: int
    season: str
    game_type: str | None
    home_team_id: int
    away_team_id: int
    home_score: int
    away_score: int
    home_before: float
    home_after: float
    away_before: float
    away_after: float
    forecast: Forecast


@dataclass(frozen=True)
class Ratings:
    """The state after a replay: the first replayed season, each team's
    latest rating, every rated game in replay order and the last game
    applied (None for an empty replay)."""

    first_season: str | None
    teams: Mapping[int, TeamRating]
    games: tuple[RatedGame, ...]
    last_nba_game_id: int | None


@runtime_checkable
class PredictionModel(Protocol):
    """The Strategy: one implementation per model key (`EloMov1` is
    `elo-mov-1`)."""

    key: str

    def replay(self, final_games: Iterable[FinalGame]) -> Ratings: ...

    def predict(self, game: UpcomingGame, ratings: Ratings) -> Forecast: ...

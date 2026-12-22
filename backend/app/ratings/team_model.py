"""The team-Elo variants measured for `elo-mov-2` (ratings-research Finding 2).

`TeamEloCandidate()` with no variant on is `elo-mov-1`, formula for formula
(it uses `app.predictions.forecasting.elo`'s own functions and constants).
Each variant is one switch:

- `margin`: the rating moves on the margin, not the result: `delta = 8 x
  (actual margin - expected margin)` Elo per point, and the win probability is
  a normal with sd 11 points on the expected margin.
- `back_to_back`: a team that played the day before is rated 30 Elo lower.
- `rolling_home`: the home edge is the mean home margin of the last
  `rolling_games` games, in Elo (until `rolling_min_games` have been seen).
"""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Sequence
from datetime import datetime, timedelta

from app.events.service import RatingGame
from app.predictions.forecasting import elo

MARGIN_K = 8.0
MARGIN_SD = 11.0
BACK_TO_BACK_ELO = 30.0
ROLLING_GAMES = 2460
ROLLING_MIN_GAMES = 100


def _normal_cdf(z: float) -> float:
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


class TeamEloCandidate:
    def __init__(
        self,
        *,
        margin: bool = False,
        back_to_back: bool = False,
        rolling_home: bool = False,
        rolling_games: int = ROLLING_GAMES,
        rolling_min_games: int = ROLLING_MIN_GAMES,
    ) -> None:
        self.margin = margin
        self.back_to_back = back_to_back
        self.rolling_home = rolling_home
        self.rolling_games = rolling_games
        self.rolling_min_games = rolling_min_games
        parts = [
            name
            for name, on in (
                ("margin", margin),
                ("back-to-back", back_to_back),
                ("rolling home edge", rolling_home),
            )
            if on
        ]
        self.description = "elo-mov-1 team model" + (" + " + " + ".join(parts) if parts else "")

    def walk_forward(self, games: Sequence[RatingGame]) -> list[float | None]:
        ratings: dict[int, tuple[float, str]] = {}
        last_day: dict[int, datetime] = {}
        margins: deque[float] = deque(maxlen=self.rolling_games)
        first_season: str | None = None
        forecasts: list[float | None] = []
        for game in games:
            if first_season is None:
                first_season = game.season
            home = self._rating(ratings, game.home_team_id, game.season, first_season)
            away = self._rating(ratings, game.away_team_id, game.season, first_season)
            if self.back_to_back:
                home -= self._tired(last_day, game.home_team_id, game.date)
                away -= self._tired(last_day, game.away_team_id, game.date)
            edge = float(elo.home_advantage_for(game.game_type))
            if self.rolling_home and edge and len(margins) >= self.rolling_min_games:
                edge = sum(margins) / len(margins) * elo.MARGIN_DIVISOR
            gap = home + edge - away
            result = game.home_score - game.away_score
            if self.margin:
                expected = gap / elo.MARGIN_DIVISOR
                forecasts.append(_normal_cdf(expected / MARGIN_SD))
                delta = MARGIN_K * (result - expected)
            else:
                forecasts.append(elo.win_probability(home, away, edge))
                delta = elo.home_rating_change(home, away, game.home_score, game.away_score, edge)
            # `home` and `away` carry the back-to-back penalty into the update only;
            # the stored rating takes the change, not the penalty.
            ratings[game.home_team_id] = (
                self._rating(ratings, game.home_team_id, game.season, first_season) + delta,
                game.season,
            )
            ratings[game.away_team_id] = (
                self._rating(ratings, game.away_team_id, game.season, first_season) - delta,
                game.season,
            )
            last_day[game.home_team_id] = last_day[game.away_team_id] = game.date
            margins.append(float(result))
        return forecasts

    @staticmethod
    def _rating(
        ratings: dict[int, tuple[float, str]], team_id: int, season: str, first_season: str
    ) -> float:
        known = ratings.get(team_id)
        if known is None:
            new_team = season != first_season
            return float(elo.NEW_FRANCHISE_RATING if new_team else elo.START_RATING)
        rating, last_season = known
        return elo.season_carryover(rating) if last_season != season else rating

    @staticmethod
    def _tired(last_day: dict[int, datetime], team_id: int, day: datetime) -> float:
        previous = last_day.get(team_id)
        if previous is not None and day.date() - previous.date() == timedelta(days=1):
            return BACK_TO_BACK_ELO
        return 0.0

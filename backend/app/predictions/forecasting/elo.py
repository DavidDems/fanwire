"""`elo-mov-1`: 538's published NBA Elo with the margin-of-victory multiplier.

The pure functions below are the whole formula; `EloMov1` and
`scripts/elo_538_check.py` both use them, so there is one copy of it.

Rules (wiki/CodeContext/Modules/0x09-predictions.md "The model: elo-mov-1"):
- start: a team first seen in the first replayed season starts at
  START_RATING; a team first seen later starts at NEW_FRANCHISE_RATING; no
  carryover on a team's first game;
- carryover: when a team's previous game is in a different season than the
  current one, its rating moves toward SEASON_MEAN (`season_carryover`);
- neutral floor: a game whose `game_type` is in NEUTRAL_GAME_TYPES gets no
  home advantage;
- zero-sum: the home team gains exactly what the away team loses.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING

from app.predictions.forecasting.base import Forecast, RatedGame, Ratings, TeamRating

if TYPE_CHECKING:
    from app.events.service import FinalGame, UpcomingGame

# --- Constants ----------------------------------------------------------------
# 538, "How We Calculate NBA Elo Ratings" (2015): the K-factor.
K = 20
# 538 (2015): home-court advantage, in Elo points.
HOME_ADVANTAGE = 100
# Ours: our data starts in 2003-04, so every team in the first replayed season
# starts at the Elo mean; the two burn-in seasons absorb the choice.
START_RATING = 1500
# 538 (2015): an expansion franchise's first rating.
NEW_FRANCHISE_RATING = 1300
# 538 (2015): between seasons a team keeps 3/4 of its rating ...
SEASON_CARRYOVER = 0.75
# ... and the other 1/4 reverts to 1505 (538, 2015).
SEASON_MEAN = 1505
# Derived from 538 (2015) "100 Elo points is worth about 3.5 points of
# margin": 100 / 3.5 = 28.57, published as 28.6.
MARGIN_DIVISOR = 28.6
# Ours (the model spec's v1 table): the NBA Cup final is the one game played
# on a neutral floor; Cup group and knockout games are `regular`.
NEUTRAL_GAME_TYPES = frozenset({"cup-final"})

# The standard Elo logistic curve, as 538 (2015) uses it: a rating gap of
# ELO_SCALE points is odds of LOGISTIC_BASE to 1.
LOGISTIC_BASE = 10
ELO_SCALE = 400

# The margin-of-victory multiplier, M = (margin + 3) ** 0.8 / (7.5 + 0.006 *
# winner_diff), as restated by DiPerna (2023) from 538's footnotes (the
# article's footnotes were not in the copy we had).
MOV_MARGIN_OFFSET = 3
MOV_EXPONENT = 0.8
MOV_BASE = 7.5
MOV_DIFF_WEIGHT = 0.006

# False: 538's nbaallelo.csv was not available on 2026-12-03, so the MOV
# formula is used as restated and is unverified (ADR 0040 item 8).
# `scripts/elo_538_check.py` verifies it against 538's own game-by-game
# ratings once the file is at hand; set True only if that check exits 0.
MOV_FORMULA_VERIFIED = False

# The places `Forecast.inputs` rounds a rating to (stored as jsonb).
INPUT_DECIMALS = 4

MOV_FORMULA = (
    f"(margin + {MOV_MARGIN_OFFSET}) ** {MOV_EXPONENT}"
    f" / ({MOV_BASE} + {MOV_DIFF_WEIGHT} * winner_diff)"
)


# --- The formula ----------------------------------------------------------------


def win_probability(home_rating: float, away_rating: float, home_advantage: float) -> float:
    """The home team's win probability."""
    gap = home_rating + home_advantage - away_rating
    return 1 / (1 + math.pow(LOGISTIC_BASE, -gap / ELO_SCALE))


def mov_multiplier(margin: float, winner_diff: float) -> float:
    """The margin-of-victory multiplier; `winner_diff` is the winner's
    rating minus the loser's, home advantage included."""
    return math.pow(margin + MOV_MARGIN_OFFSET, MOV_EXPONENT) / (
        MOV_BASE + MOV_DIFF_WEIGHT * winner_diff
    )


def home_rating_change(
    home_rating: float,
    away_rating: float,
    home_score: int,
    away_score: int,
    home_advantage: float,
) -> float:
    """The home team's rating change; the away team's is its negative.
    K * M * (S - p_home). A tie has no winner and raises ValueError."""
    if home_score == away_score:
        raise ValueError(f"a tie ({home_score}-{away_score}) has no winner")
    p_home = win_probability(home_rating, away_rating, home_advantage)
    home_diff = home_rating + home_advantage - away_rating
    home_won = home_score > away_score
    actual = 1 if home_won else 0
    winner_diff = home_diff if home_won else -home_diff
    multiplier = mov_multiplier(abs(home_score - away_score), winner_diff)
    return K * multiplier * (actual - p_home)


def expected_margin(home_rating: float, away_rating: float, home_advantage: float) -> float:
    """The home team's expected points margin."""
    return (home_rating + home_advantage - away_rating) / MARGIN_DIVISOR


def season_carryover(rating: float) -> float:
    """A rating carried into a new season, reverted toward SEASON_MEAN."""
    return SEASON_CARRYOVER * rating + (1 - SEASON_CARRYOVER) * SEASON_MEAN


def home_advantage_for(game_type: str | None) -> int:
    """HOME_ADVANTAGE, or 0 on a neutral floor."""
    return 0 if game_type in NEUTRAL_GAME_TYPES else HOME_ADVANTAGE


# --- The model ------------------------------------------------------------------


def _rating_before(
    team_id: int,
    season: str,
    teams: Mapping[int, TeamRating],
    first_season: str | None,
) -> tuple[float, int | None]:
    """A team's pre-game rating (start rule, then carryover) and its last
    game id (None for a team not yet rated)."""
    current = teams.get(team_id)
    if current is None:
        new_team = first_season is not None and season != first_season
        return float(NEW_FRANCHISE_RATING if new_team else START_RATING), None
    if current.season != season:
        return season_carryover(current.rating), current.last_nba_game_id
    return current.rating, current.last_nba_game_id


def _forecast(
    game: FinalGame | UpcomingGame,
    teams: Mapping[int, TeamRating],
    first_season: str | None,
    last_game: int | None,
) -> tuple[Forecast, float, float, int]:
    """The one forecast path, shared by `replay` (walk-forward) and
    `predict` (live): the forecast, the two pre-game ratings and H."""
    home, home_last = _rating_before(game.home_team_id, game.season, teams, first_season)
    away, away_last = _rating_before(game.away_team_id, game.season, teams, first_season)
    advantage = home_advantage_for(game.game_type)
    forecast = Forecast(
        home_win_prob=win_probability(home, away, advantage),
        expected_margin=expected_margin(home, away, advantage),
        expected_total=None,
        inputs={
            "home_rating": round(home, INPUT_DECIMALS),
            "away_rating": round(away, INPUT_DECIMALS),
            "home_advantage": advantage,
            "home_last_game": home_last,
            "away_last_game": away_last,
            "last_game": last_game,
        },
    )
    return forecast, home, away, advantage


class EloMov1:
    """`elo-mov-1`, a `PredictionModel`."""

    key: str = "elo-mov-1"

    def params(self) -> dict[str, object]:
        """The model's constants, JSON-safe (stored with the model row)."""
        return {
            "k": K,
            "home_advantage": HOME_ADVANTAGE,
            "start_rating": START_RATING,
            "new_franchise_rating": NEW_FRANCHISE_RATING,
            "season_carryover": SEASON_CARRYOVER,
            "season_mean": SEASON_MEAN,
            "margin_divisor": MARGIN_DIVISOR,
            "neutral_game_types": sorted(NEUTRAL_GAME_TYPES),
            "mov_formula": MOV_FORMULA,
            "mov_formula_verified": MOV_FORMULA_VERIFIED,
        }

    def replay(self, final_games: Iterable[FinalGame]) -> Ratings:
        """Every completed game in (date, nba_game_id) order. A 0-0 game is
        skipped (the `Game.completed` rule); a scored tie raises ValueError."""
        teams: dict[int, TeamRating] = {}
        rated: list[RatedGame] = []
        first_season: str | None = None
        last_game: int | None = None
        for game in sorted(final_games, key=lambda g: (g.date, g.nba_game_id)):
            if game.home_score + game.away_score == 0:
                continue
            if game.home_score == game.away_score:
                raise ValueError(
                    f"game {game.nba_game_id} is a scored tie "
                    f"({game.home_score}-{game.away_score}); the NBA has none"
                )
            if first_season is None:
                first_season = game.season
            forecast, home, away, advantage = _forecast(game, teams, first_season, last_game)
            delta = home_rating_change(home, away, game.home_score, game.away_score, advantage)
            home_after, away_after = home + delta, away - delta
            teams[game.home_team_id] = TeamRating(
                game.home_team_id, home_after, game.season, game.nba_game_id
            )
            teams[game.away_team_id] = TeamRating(
                game.away_team_id, away_after, game.season, game.nba_game_id
            )
            last_game = game.nba_game_id
            rated.append(
                RatedGame(
                    nba_game_id=game.nba_game_id,
                    season=game.season,
                    game_type=game.game_type,
                    home_team_id=game.home_team_id,
                    away_team_id=game.away_team_id,
                    home_score=game.home_score,
                    away_score=game.away_score,
                    home_before=home,
                    home_after=home_after,
                    away_before=away,
                    away_after=away_after,
                    forecast=forecast,
                )
            )
        return Ratings(
            first_season=first_season,
            teams=teams,
            games=tuple(rated),
            last_nba_game_id=last_game,
        )

    def predict(self, game: UpcomingGame, ratings: Ratings) -> Forecast:
        """The forecast for `game` from `ratings`, by the same rules as replay."""
        forecast, _, _, _ = _forecast(
            game, ratings.teams, ratings.first_season, ratings.last_nba_game_id
        )
        return forecast

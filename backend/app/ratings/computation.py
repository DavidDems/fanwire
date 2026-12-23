"""The Fanwire Rating's formula as pure functions (wiki/CodeContext/Modules/0x0A-ratings.md).

Nothing here reads a database or keeps state: `app.ratings.replay` threads the
state through these functions game by game.

A game's units: a *line* is one player's played row, a *share* `c` is the
fraction of the game a line was on court counted in players (`seconds / (team
seconds / 5)`, so a team's shares sum to 5), `s = c / 5` is its weight in the
team, and `G` is the performance score in points per 100 possessions.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from operator import attrgetter, mul

from app.events.service import RatingGame, RatingLine
from app.ratings.params import STAT_NAMES, RatingParams

# 538's conversion, as `elo-mov-1`: 100 Elo is about 3.5 points of margin.
ELO_PER_POINT = 28.6
# The Elo logistic curve, as `elo-mov-1`.
ELO_SCALE = 400
LOGISTIC_BASE = 10
# A player-rating mean of 1500 is the league average of the season.
MEAN_RATING = 1500.0
# The cup final is the one game on a neutral floor (as `elo-mov-1`).
NEUTRAL_GAME_TYPES = frozenset({"cup-final"})
# The `FTA` weight of a possession.
FREE_THROW_POSSESSIONS = 0.44

_stats = attrgetter(*STAT_NAMES)


def team_possessions(lines: Sequence[RatingLine]) -> float:
    """FGA - OREB + TOV + 0.44 x FTA, summed over the team's lines."""
    return sum(x.fga - x.oreb + x.tov + FREE_THROW_POSSESSIONS * x.fta for x in lines)


def game_possessions(home: Sequence[RatingLine], away: Sequence[RatingLine]) -> float:
    """The mean of the two teams' possessions."""
    return (team_possessions(home) + team_possessions(away)) / 2


def on_court_share(seconds: int, team_seconds: int) -> float:
    """`seconds / (team_seconds / 5)`: 1.0 for a player on court all game."""
    return seconds / (team_seconds / 5)


def stat_rate(stat: float, share: float, possessions: float) -> float:
    """A stat per 100 on-court possessions."""
    return 100 * stat / (share * possessions)


def elo_from_g(g: float, possessions: float) -> float:
    """G (points per 100) over the game's possessions, in Elo."""
    return ELO_PER_POINT * g * possessions / 100


def expected_elo(
    rating: float, opponent_strength: float, home_edge: float, *, home: bool, neutral: bool
) -> float:
    """A player's expected score in Elo: his rating minus the opposing team's
    strength, plus the home edge for the home side and minus it for the
    visitors (0 on a neutral floor)."""
    edge = 0.0 if neutral else (home_edge if home else -home_edge)
    return rating - opponent_strength + edge


def uncertainty(seconds_seen: int, b: float, h: float) -> float:
    """`u = 1 + b h / (h + seconds seen)`: a new player moves faster."""
    return 1 + b * h / (h + seconds_seen)


def is_neutral(game: RatingGame) -> bool:
    return game.game_type in NEUTRAL_GAME_TYPES


@dataclass(frozen=True, slots=True)
class Sides:
    """A rateable game split by team: the home and away lines and the game's
    possessions."""

    home: list[RatingLine]
    away: list[RatingLine]
    possessions: float


def split_game(game: RatingGame) -> Sides | None:
    """The game's two sides, or None when a side has no played line or the
    game has no possessions: such a game says nothing about its opponent's
    strength and is not rated."""
    home = [x for x in game.lines if x.team_id == game.home_team_id]
    away = [x for x in game.lines if x.team_id == game.away_team_id]
    if not home or not away:
        return None
    possessions = game_possessions(home, away)
    if possessions <= 0:
        return None
    return Sides(home, away, possessions)


class LeagueRates:
    """League stat rates from the games added so far: per stat, 100 x the
    stat's total over the on-court possessions it was played in. A game's
    on-court possessions are `5 x possessions` for each side, so the rate is
    per player on court, the unit a line's own rate is in."""

    def __init__(self) -> None:
        self._sums = [0.0] * len(STAT_NAMES)
        self._exposure = 0.0

    @property
    def empty(self) -> bool:
        return self._exposure == 0.0

    def add_game(self, game: RatingGame, sides: Sides | None = None) -> None:
        sides = sides or split_game(game)
        if sides is None:
            return
        columns = zip(*(_stats(x) for x in game.lines), strict=True)
        for index, column in enumerate(columns):
            self._sums[index] += sum(column)
        self._exposure += 10 * sides.possessions

    def rates(self) -> dict[str, float]:
        if self.empty:
            return dict.fromkeys(STAT_NAMES, 0.0)
        return {
            name: 100 * total / self._exposure
            for name, total in zip(STAT_NAMES, self._sums, strict=True)
        }

    def weighted_baseline(self, weights: Mapping[str, float]) -> float:
        """The sum of `weight x league rate` over the stats: what a league
        average line scores before the team anchor."""
        rates = self.rates()
        return sum(weight * rates[name] for name, weight in weights.items())


@dataclass(frozen=True, slots=True)
class PerformanceScores:
    """`g` is each player's anchored G (points per 100 possessions); the
    game's possessions are returned with it for the Elo conversion."""

    g: dict[int, float]
    possessions: float


def _weight_vector(params: RatingParams) -> tuple[float, ...]:
    return tuple(params.weights.get(name, 0.0) for name in STAT_NAMES)


def _reliability(share: float, params: RatingParams) -> float:
    """`share / (share + m)`: how much of a line's gap to its team counts."""
    m = params.reliability_minutes
    return share / (share + m) if m > 0.0 else 1.0


def performance_scores(
    game: RatingGame, baseline: float, params: RatingParams, sides: Sides | None = None
) -> PerformanceScores:
    """Each played line's G: `sum(weight x (rate - league rate))` from the box
    score, then one shift per team so the seconds-weighted mean of its players'
    G equals the team's actual net points per 100 possessions (the margin
    capped when `margin_cap` is set). The game must be rateable (`split_game`)."""
    sides = sides or split_game(game)
    if sides is None:
        raise ValueError(f"game {game.nba_game_id} is not rateable")
    home, away, possessions = sides.home, sides.away, sides.possessions
    margin = float(game.home_score - game.away_score)
    if params.margin_cap is not None:
        margin = max(-params.margin_cap, min(params.margin_cap, margin))
    weights = _weight_vector(params)
    scores: dict[int, float] = {}
    for lines, signed_margin in ((home, margin), (away, -margin)):
        team_seconds = sum(x.seconds for x in lines)
        raw = []
        for x in lines:
            share = on_court_share(x.seconds, team_seconds)
            weighted = sum(map(mul, weights, _stats(x)))
            raw.append(100 / (share * possessions) * weighted - baseline)
        target = 100 * signed_margin / possessions
        mean = sum(x.seconds * g for x, g in zip(lines, raw, strict=True)) / team_seconds
        if params.deviation_scale != 1.0 or params.reliability_minutes > 0.0:
            raw = [
                mean
                + params.deviation_scale
                * _reliability(on_court_share(x.seconds, team_seconds), params)
                * (g - mean)
                for x, g in zip(lines, raw, strict=True)
            ]
            mean = sum(x.seconds * g for x, g in zip(lines, raw, strict=True)) / team_seconds
        shift = params.anchor * (target - mean)
        for x, g in zip(lines, raw, strict=True):
            scores[x.player_id] = g + shift
    return PerformanceScores(scores, possessions)


@dataclass(frozen=True, slots=True)
class GameUpdate:
    """One game's rating changes (before they are applied), each player's G,
    and each team's strength (seconds-weighted mean rating) before the game."""

    changes: dict[int, float]
    g: dict[int, float]
    strength: dict[int, float]


def team_strength(lines: Sequence[RatingLine], ratings: Mapping[int, float]) -> float:
    seconds = sum(x.seconds for x in lines)
    return sum(ratings[x.player_id] * x.seconds for x in lines) / seconds


def game_updates(
    game: RatingGame,
    ratings: Mapping[int, float],
    seen: Mapping[int, int],
    baseline: float,
    params: RatingParams,
    sides: Sides | None = None,
) -> GameUpdate:
    """The change to each played line's rating: `K x u x s x (G_elo -
    expected)`, `s` the player's seconds over his team's. Before `u`, a team's
    changes sum to `K x (actual - expected team margin in Elo)`, so one
    player's `s` times his gap is his share of the team's."""
    sides = sides or split_game(game)
    if sides is None:
        raise ValueError(f"game {game.nba_game_id} is not rateable")
    scored = performance_scores(game, baseline, params, sides)
    home, away = sides.home, sides.away
    strength = {
        game.home_team_id: team_strength(home, ratings),
        game.away_team_id: team_strength(away, ratings),
    }
    neutral = is_neutral(game)
    changes: dict[int, float] = {}
    for lines, is_home, opponent in (
        (home, True, game.away_team_id),
        (away, False, game.home_team_id),
    ):
        team_seconds = sum(x.seconds for x in lines)
        for x in lines:
            actual = elo_from_g(scored.g[x.player_id], scored.possessions)
            expected = expected_elo(
                ratings[x.player_id],
                strength[opponent],
                params.home_edge,
                home=is_home,
                neutral=neutral,
            )
            weight = uncertainty(seen[x.player_id], params.uncertainty_b, params.uncertainty_h)
            changes[x.player_id] = (
                params.k * weight * (x.seconds / team_seconds) * (actual - expected)
            )
    return GameUpdate(changes, scored.g, strength)


def weighted_spread(ratings: Mapping[int, float], seconds: Mapping[int, int]) -> float:
    """The seconds-weighted standard deviation of the ratings of the players
    in `seconds`."""
    total = sum(seconds.values())
    mean = sum(ratings[p] * s for p, s in seconds.items()) / total
    return math.sqrt(sum(s * (ratings[p] - mean) ** 2 for p, s in seconds.items()) / total)


def carry_over(rating: float, params: RatingParams) -> float:
    """A rating moved toward 1500 by the carryover share."""
    return MEAN_RATING + params.carryover * (rating - MEAN_RATING)


def season_boundary(
    ratings: Mapping[int, float],
    season_seconds: Mapping[int, int],
    params: RatingParams,
    target_spread: float | None,
) -> dict[int, float]:
    """Every rating after a season ends: the players who played it
    (`season_seconds`) move toward 1500 by the carryover share; then every
    rating shifts so the seconds-weighted mean over those players is 1500; and
    with `spread_rescale` on and a `target_spread`, every rating is rescaled
    about 1500 so their spread is the target."""
    moved = {
        pid: carry_over(r, params) if pid in season_seconds else r for pid, r in ratings.items()
    }
    total = sum(season_seconds.values())
    if total == 0:
        return moved
    mean = sum(moved[p] * s for p, s in season_seconds.items()) / total
    shifted = {pid: r + (MEAN_RATING - mean) for pid, r in moved.items()}
    if params.spread_rescale and target_spread is not None:
        spread = weighted_spread(shifted, season_seconds)
        if spread > 0:
            factor = target_spread / spread
            return {pid: MEAN_RATING + (r - MEAN_RATING) * factor for pid, r in shifted.items()}
    return shifted

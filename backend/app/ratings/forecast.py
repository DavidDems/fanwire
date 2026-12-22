"""Forecasting one game from two lineups (wiki/CodeContext/Modules/0x0A-ratings.md)."""

from __future__ import annotations

import math
from bisect import bisect_left
from collections.abc import Sequence

from app.events.service import RatingGame
from app.ratings.computation import ELO_SCALE, LOGISTIC_BASE
from app.ratings.params import RatingParams
from app.ratings.run import RatingRun

Lineup = Sequence[tuple[float, float]]


def _strength(lineup: Lineup) -> float:
    return sum(rating * seconds for rating, seconds in lineup) / sum(s for _, s in lineup)


def lineup_probability(
    home: Lineup, away: Lineup, params: RatingParams, *, neutral: bool = False
) -> float:
    """`p_home = 1 / (1 + 10 ** (-(T_home + H - T_away) / 400))` where `T` is
    a lineup's seconds-weighted mean rating (`(rating, seconds)` pairs) and `H`
    the home edge, 0 on a neutral floor."""
    edge = 0.0 if neutral else params.home_edge
    gap = (_strength(home) + edge - _strength(away)) * params.forecast_temperature
    return 1 / (1 + math.pow(LOGISTIC_BASE, -gap / ELO_SCALE))


def projected_lineup(
    team_id: int, before_game: RatingGame, run: RatingRun, params: RatingParams
) -> list[tuple[int, float]]:
    """Each player's mean seconds for the team over its last `N` games before
    `before_game` (by date, then nba_game_id), a game missed counting 0. There
    is no injury feed. Reads only earlier games, never the one forecast."""
    entries = run.lineups.get(team_id, [])
    end = bisect_left(entries, (before_game.date, before_game.nba_game_id))
    recent = entries[max(0, end - params.projection_games) : end]
    if not recent:
        return []
    totals: dict[int, int] = {}
    for _, _, lineup in recent:
        for player_id, seconds in lineup:
            totals[player_id] = totals.get(player_id, 0) + seconds
    games = len(recent)
    return sorted(
        ((player_id, total / games) for player_id, total in totals.items()),
        key=lambda item: (-item[1], item[0]),
    )

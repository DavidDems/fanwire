"""GET /events/players/{player_id}/seasons/{season}/ranks (FRONTEND-073):
one player's regular-season points, rebounds, assists and field-goal
percentage in one season, each with the player's league rank.

A rank is a competition rank (ties share it, the next skips) among the
players who qualify under the rule the season's leader boards apply
(app.events.service.leader_boards): `_games_rule`'s games minimum, and for
field-goal percentage also the made minimum on pace for its board and at
least one attempt. So a qualified player's rank agrees with their place on
the matching board. Values compare exactly, by cross-multiplying integer
totals, as the boards compare Fractions.

Two queries whatever the season's size: `_games_rule`'s one, then one
self-join of the season's player_season_totals rows (about 500 a season).
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, aliased

from app.events.models import PlayerSeasonTotals
from app.events.service import (
    PERCENTAGE_BOARDS,
    REGULAR,
    GamesRule,
    _games_rule,
    _on_pace,
    _pct,
    _per_game,
)

# The count stats the ranks read: each a per-game average.
COUNT_STATS: tuple[str, ...] = ("points", "rebounds", "assists")
FIELD_GOAL_PCT = "field_goal_pct"


@dataclass(frozen=True)
class StatRank:
    """`value`: the player's figure; `rank`: null when they don't qualify."""

    value: float | None
    rank: int | None


@dataclass(frozen=True)
class PlayerSeasonRanks:
    season: str
    points: StatRank
    rebounds: StatRank
    assists: StatRank
    field_goal_pct: StatRank


def _minimum_made(games_rule: GamesRule) -> int:
    """The field-goal percentage board's made minimum for the season."""
    board = PERCENTAGE_BOARDS[FIELD_GOAL_PCT]
    return _on_pace(board.minimum_made, games_rule.team_games, games_rule.complete)


def player_season_ranks(session: Session, player_id: int, season: str) -> PlayerSeasonRanks | None:
    """None when the player has no played regular-season line in `season`
    (or does not exist): the route's 404."""
    games_rule = _games_rule(session, season)
    minimum_made = _minimum_made(games_rule)

    mine = aliased(PlayerSeasonTotals, name="mine")
    other = aliased(PlayerSeasonTotals, name="other")
    other_qualifies = other.games >= games_rule.minimum
    # How many qualified players are strictly ahead: the rank, less one.
    ahead = [
        func.count(other.id).filter(
            other_qualifies,
            getattr(other, stat) * mine.games > getattr(mine, stat) * other.games,
        )
        for stat in COUNT_STATS
    ]
    ahead.append(
        func.count(other.id).filter(
            other_qualifies,
            other.field_goals_attempted > 0,
            other.field_goals_made >= minimum_made,
            other.field_goals_made * mine.field_goals_attempted
            > mine.field_goals_made * other.field_goals_attempted,
        )
    )
    row = session.execute(
        select(
            mine.games,
            *(getattr(mine, stat) for stat in COUNT_STATS),
            mine.field_goals_made,
            mine.field_goals_attempted,
            *ahead,
        )
        .select_from(mine)
        .join(other, and_(other.season == mine.season, other.game_type == mine.game_type))
        .where(mine.player_id == player_id, mine.season == season, mine.game_type == REGULAR)
        .group_by(mine.id)
    ).one_or_none()
    if row is None:
        return None

    games, points, rebounds, assists, made, attempted, *counts = row
    qualifies = games >= games_rule.minimum
    shoots = qualifies and attempted > 0 and made >= minimum_made

    def ranked(value: float | None, ahead_count: int, qualified: bool) -> StatRank:
        return StatRank(value=value, rank=ahead_count + 1 if qualified else None)

    return PlayerSeasonRanks(
        season=season,
        points=ranked(_per_game(points, games), counts[0], qualifies),
        rebounds=ranked(_per_game(rebounds, games), counts[1], qualifies),
        assists=ranked(_per_game(assists, games), counts[2], qualifies),
        field_goal_pct=ranked(_pct(made, attempted), counts[3], shoots),
    )

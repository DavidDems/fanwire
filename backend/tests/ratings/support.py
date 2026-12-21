"""Builders for the ratings tests: games made of plain `RatingLine`s, no database."""

from __future__ import annotations

import random
from datetime import datetime, timedelta

from app.events.service import RatingGame, RatingLine

_next_game_id = iter(range(1, 10_000_000))


def line(player_id: int, team_id: int, seconds: int = 2400, **stats: int | None) -> RatingLine:
    values: dict[str, int | None] = dict.fromkeys(
        (
            "fgm",
            "fga",
            "tpm",
            "tpa",
            "ftm",
            "fta",
            "oreb",
            "dreb",
            "ast",
            "stl",
            "blk",
            "tov",
            "pf",
            "pts",
        ),
        0,
    )
    values["plus_minus"] = None
    values.update(stats)
    return RatingLine(player_id=player_id, team_id=team_id, seconds=seconds, **values)  # type: ignore[arg-type]


def game(
    nba_game_id: int,
    home: tuple[int, list[RatingLine]],
    away: tuple[int, list[RatingLine]],
    *,
    scores: tuple[int, int] = (100, 90),
    date: datetime | None = None,
    season: str = "1979-80",
    game_type: str = "regular",
) -> RatingGame:
    return RatingGame(
        id=nba_game_id,
        nba_game_id=nba_game_id,
        date=date or datetime(1979, 11, 1) + timedelta(days=nba_game_id),
        season=season,
        game_type=game_type,
        home_team_id=home[0],
        away_team_id=away[0],
        home_score=scores[0],
        away_score=scores[1],
        lines=tuple(home[1]) + tuple(away[1]),
    )


def five(team_id: int, first_player: int, **stats: int) -> list[RatingLine]:
    """Five players on 2880 s each (a full 48 minutes of five)."""
    return [line(first_player + n, team_id, 2880, **stats) for n in range(5)]


def random_game(rng: random.Random, number: int, season: str, teams: tuple[int, int]) -> RatingGame:
    lines: list[RatingLine] = []
    for team_id in teams:
        for n in range(rng.randint(2, 6)):
            shots = rng.randint(0, 20)
            lines.append(
                line(
                    team_id * 100 + n,
                    team_id,
                    rng.randint(300, 2400),
                    fga=shots,
                    fgm=rng.randint(0, shots),
                    fta=rng.randint(0, 8),
                    oreb=rng.randint(0, 4),
                    dreb=rng.randint(0, 8),
                    ast=rng.randint(0, 9),
                    tov=rng.randint(0, 5),
                    pts=rng.randint(0, 30),
                )
            )
    return game(
        number,
        (teams[0], [x for x in lines if x.team_id == teams[0]]),
        (teams[1], [x for x in lines if x.team_id == teams[1]]),
        scores=(rng.randint(80, 130), rng.randint(80, 130)),
        season=season,
    )

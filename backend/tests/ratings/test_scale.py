"""A replay of 60,000 games of 20 lines each runs under 30 s (RATINGS-001)."""

from __future__ import annotations

import random
import time
from datetime import datetime, timedelta

from app.events.service import RatingGame, RatingLine
from app.ratings.params import DEFAULT_PARAMS
from app.ratings.replay import replay

GAMES = 60_000
TEAMS = 30
SEASON_LENGTH = 1_300
LIMIT_SECONDS = 30.0


def _synthetic(rng: random.Random) -> list[RatingGame]:
    games = []
    start = datetime(1979, 10, 20)
    for n in range(GAMES):
        season_index, within = divmod(n, SEASON_LENGTH)
        season = f"{1979 + season_index}-{(80 + season_index) % 100:02d}"
        home, away = rng.sample(range(TEAMS), 2)
        lines = []
        for team in (home, away):
            for slot in range(10):
                shots = rng.randint(0, 18)
                lines.append(
                    RatingLine(
                        player_id=team * 20 + slot + season_index * 3,
                        team_id=team,
                        seconds=rng.randint(200, 2400) if slot else 2400,
                        fgm=shots // 2,
                        fga=shots,
                        tpm=0,
                        tpa=shots // 4,
                        ftm=2,
                        fta=3,
                        oreb=1,
                        dreb=3,
                        ast=2,
                        stl=1,
                        blk=0,
                        tov=1,
                        pf=2,
                        pts=shots,
                        plus_minus=None,
                    )
                )
        games.append(
            RatingGame(
                id=n + 1,
                nba_game_id=n + 1,
                date=start + timedelta(days=season_index * 365 + within // 8),
                season=season,
                game_type="regular",
                home_team_id=home,
                away_team_id=away,
                home_score=rng.randint(85, 125),
                away_score=rng.randint(85, 125),
                lines=tuple(lines),
            )
        )
    return games


def test_sixty_thousand_games_replay_under_thirty_seconds():
    games = _synthetic(random.Random(1))
    # Processor time: files run side by side, and waiting for a turn is not the replay's cost.
    started = time.process_time()
    run = replay(games, DEFAULT_PARAMS)
    elapsed = time.process_time() - started
    assert len(run.teams) == TEAMS
    assert elapsed < LIMIT_SECONDS, f"{elapsed:.1f} s"

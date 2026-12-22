"""The team-Elo variants RATINGS-002 measures for `elo-mov-2` (research Finding 2)."""

from __future__ import annotations

import math
import random
from datetime import datetime, timedelta

import pytest

from app.ratings.evaluate import EloMov1Candidate
from app.ratings.team_model import TeamEloCandidate
from tests.ratings.support import five, game


def _games(count: int = 120, seed: int = 4):
    rng = random.Random(seed)
    games = []
    day = datetime(2003, 10, 28)
    for n in range(count):
        home, away = rng.sample([10, 20, 30, 40], 2)
        season = "2003-04" if n < count // 2 else "2004-05"
        day += timedelta(days=rng.choice([0, 1, 1, 2]))
        games.append(
            game(
                n + 1,
                (home, five(home, home * 10, fga=20)),
                (away, five(away, away * 10, fga=20)),
                scores=(rng.randint(85, 120), rng.randint(85, 120) + 1),
                date=day,
                season=season,
            )
        )
    return games


def test_with_no_variant_on_it_is_elo_mov_1_exactly():
    games = [g for g in _games() if g.home_score != g.away_score]
    assert TeamEloCandidate().walk_forward(games) == pytest.approx(
        EloMov1Candidate().walk_forward(games)
    )


def test_a_margin_rating_forecasts_with_a_normal_of_sd_11_on_the_expected_margin():
    first = game(1, (10, five(10, 100, fga=20)), (20, five(20, 200, fga=20)), scores=(100, 90))
    (p,) = TeamEloCandidate(margin=True).walk_forward([first])
    # equal ratings, home edge 100 Elo = 100 / 28.6 points; p = Phi(3.4965 / 11)
    z = (100 / 28.6) / 11
    assert p == pytest.approx(0.5 * (1 + math.erf(z / math.sqrt(2))))


def test_a_margin_rating_moves_8_elo_per_point_of_surprise():
    a = game(1, (10, five(10, 100, fga=20)), (20, five(20, 200, fga=20)), scores=(110, 90))
    b = game(2, (10, five(10, 100, fga=20)), (20, five(20, 200, fga=20)), scores=(100, 90))
    candidate = TeamEloCandidate(margin=True)
    first, second = candidate.walk_forward([a, b])
    # after a, home rating rose by 8 * (20 - 100/28.6) = 8 * 16.5035 = 132.03
    delta = 8 * (20 - 100 / 28.6)
    gap = (delta * 2) + 100  # home up delta, away down delta, plus the edge
    z = (gap / 28.6) / 11
    assert second == pytest.approx(0.5 * (1 + math.erf(z / math.sqrt(2))), abs=1e-9)
    assert first < second


def test_a_back_to_back_costs_the_tired_team_30_elo_in_the_forecast_only():
    day1 = datetime(2003, 11, 1)
    g1 = game(
        1, (10, five(10, 100, fga=20)), (20, five(20, 200, fga=20)), scores=(100, 90), date=day1
    )
    # team 10 plays again the next day at home against team 30, who rested
    g2 = game(
        2,
        (10, five(10, 100, fga=20)),
        (30, five(30, 300, fga=20)),
        scores=(100, 90),
        date=day1 + timedelta(days=1),
    )
    # and a rested team 10 two days later
    g3 = game(
        3,
        (10, five(10, 100, fga=20)),
        (30, five(30, 300, fga=20)),
        scores=(100, 90),
        date=day1 + timedelta(days=3),
    )
    plain = TeamEloCandidate().walk_forward([g1, g2])
    tired = TeamEloCandidate(back_to_back=True).walk_forward([g1, g2])
    assert tired[0] == pytest.approx(plain[0])  # no previous game
    assert tired[1] < plain[1]
    rested = TeamEloCandidate(back_to_back=True).walk_forward([g1, g3])
    assert rested[1] == pytest.approx(TeamEloCandidate().walk_forward([g1, g3])[1])


def test_a_rolling_home_edge_is_the_mean_home_margin_of_the_last_games():
    games = [
        game(n, (10, five(10, 100, fga=20)), (20, five(20, 200, fga=20)), scores=(107, 100))
        for n in range(1, 6)
    ]
    candidate = TeamEloCandidate(rolling_home=True, rolling_games=4, rolling_min_games=4)
    plain = TeamEloCandidate(rolling_home=False)
    rolled, fixed = candidate.walk_forward(games), plain.walk_forward(games)
    assert rolled[:4] == pytest.approx(fixed[:4])  # fewer than 4 games seen: edge 100
    # 5th game: edge = 7 points * 28.6 = 200.2 Elo instead of 100
    assert rolled[4] > fixed[4]


def test_the_description_names_the_variants():
    assert "margin" in TeamEloCandidate(margin=True).description
    assert TeamEloCandidate().description == "elo-mov-1 team model"

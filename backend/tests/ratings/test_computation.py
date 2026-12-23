"""Hand-worked numbers for app.ratings.computation (RATINGS-001).

Each expected value is worked on paper in the comment above it.
"""

from __future__ import annotations

import dataclasses
import random

import pytest

from app.ratings import computation as c
from app.ratings.params import STARTING_PARAMS
from tests.ratings.support import five, game, line, random_game


def test_team_possessions_is_fga_minus_oreb_plus_tov_plus_44_percent_of_fta():
    lines = [
        line(1, 10, fga=10, oreb=2, tov=3, fta=5),
        line(2, 10, fga=20, oreb=1, tov=1, fta=0),
    ]
    # 30 FGA - 3 OREB + 4 TOV + 0.44 * 5 FTA = 33.2
    assert c.team_possessions(lines) == pytest.approx(33.2)


def test_the_games_possessions_are_the_mean_of_the_two_teams():
    home = [line(1, 10, fga=40, oreb=5, tov=10, fta=10)]  # 40 - 5 + 10 + 4.4 = 49.4
    away = [line(2, 20, fga=30, oreb=2, tov=8, fta=0)]  # 30 - 2 + 8 = 36
    assert c.game_possessions(home, away) == pytest.approx(42.7)


def test_on_court_share_is_seconds_over_a_fifth_of_the_teams_seconds():
    # team 14400 s (five full games of 48:00): a fifth is 2880; 1800 / 2880
    assert c.on_court_share(1800, 14400) == pytest.approx(0.625)
    assert c.on_court_share(2880, 14400) == pytest.approx(1.0)


def test_a_rate_is_per_100_on_court_possessions():
    # 6 stat over share 0.625 and 96 possessions: 100 * 6 / (0.625 * 96) = 10
    assert c.stat_rate(6, 0.625, 96.0) == pytest.approx(10.0)


def test_league_rates_come_from_the_games_added_and_start_empty():
    league = c.LeagueRates()
    assert league.empty
    assert league.weighted_baseline({"pts": 1.0}) == 0.0
    # Two full-five teams; every line 4 pts, 2 ast. Per team: possessions are
    # fga 5*10 - 0 + 0 = 50 -> game possessions 50; every share 1.0.
    g = game(
        1, (10, five(10, 100, pts=4, ast=2, fga=10)), (20, five(20, 200, pts=4, ast=2, fga=10))
    )
    league.add_game(g)
    assert not league.empty
    rates = league.rates()
    # 10 lines * 4 pts = 40 over exposure 10 shares * 50 poss = 500: 100*40/500 = 8
    assert rates["pts"] == pytest.approx(8.0)
    assert rates["ast"] == pytest.approx(4.0)
    assert league.weighted_baseline({"pts": 0.5, "ast": 2.0}) == pytest.approx(0.5 * 8 + 2 * 4)


def test_performance_scores_are_anchored_to_the_actual_net_rating():
    # Home 100-90 over 100 possessions (fga 100 split over five). Only pts
    # weighted 1.0, baseline 0: raw G = pts rate; the anchor then shifts both
    # teams so the seconds-weighted mean of G is the team's net per 100.
    home = [line(1, 10, 2880, fga=20, pts=30), line(2, 10, 2880, fga=20, pts=10)] + [
        line(n, 10, 2880, fga=20) for n in (3, 4, 5)
    ]
    away = [line(n, 20, 2880, fga=20) for n in (6, 7, 8, 9, 10)]
    g = game(1, (10, home), (20, away), scores=(100, 90))
    params = dataclasses.replace(STARTING_PARAMS, weights={"pts": 1.0})
    scores = c.performance_scores(g, baseline=0.0, params=params)
    # possessions: each team fga 100 -> 100. Net per 100: home +10, away -10.
    assert sum(scores.g[n] for n in (1, 2, 3, 4, 5)) / 5 == pytest.approx(10.0)
    assert sum(scores.g[n] for n in (6, 7, 8, 9, 10)) / 5 == pytest.approx(-10.0)
    # Within the home team the order is the box-score order and the gap is
    # kept: player 1's pts rate is 100*30/(1*100) = 30, player 2's 10.
    assert scores.g[1] - scores.g[2] == pytest.approx(20.0)
    assert scores.possessions == pytest.approx(100.0)


def test_the_margin_cap_limits_the_margin_the_anchor_uses():
    home, away = five(10, 1, fga=20), five(20, 6, fga=20)
    g = game(1, (10, home), (20, away), scores=(130, 90))  # margin 40, 100 poss
    capped = dataclasses.replace(STARTING_PARAMS, weights={"pts": 1.0}, margin_cap=15.0)
    uncapped = dataclasses.replace(STARTING_PARAMS, weights={"pts": 1.0})
    assert c.performance_scores(g, 0.0, capped).g[1] == pytest.approx(15.0)
    assert c.performance_scores(g, 0.0, uncapped).g[1] == pytest.approx(40.0)


def test_the_baseline_is_subtracted_before_the_anchor_so_it_cancels_within_a_team():
    home, away = five(10, 1, fga=20, pts=2), five(20, 6, fga=20)
    g = game(1, (10, home), (20, away))
    params = dataclasses.replace(STARTING_PARAMS, weights={"pts": 1.0})
    a = c.performance_scores(g, 0.0, params).g
    b = c.performance_scores(g, 7.5, params).g
    assert a == pytest.approx(b)


def test_g_converts_to_elo_at_28_6_per_point_over_the_games_possessions():
    # 10 points per 100 over 90 possessions = 9 points of margin = 257.4 Elo.
    assert c.elo_from_g(10.0, 90.0) == pytest.approx(28.6 * 9)


def test_expected_is_rating_minus_opponent_plus_the_home_edge_for_the_home_side():
    assert c.expected_elo(1550.0, 1500.0, 100.0, home=True, neutral=False) == pytest.approx(150.0)
    assert c.expected_elo(1550.0, 1500.0, 100.0, home=False, neutral=False) == pytest.approx(-50.0)
    assert c.expected_elo(1550.0, 1500.0, 100.0, home=True, neutral=True) == pytest.approx(50.0)


def test_the_uncertainty_multiplier_is_one_plus_b_h_over_h_plus_seconds_seen():
    # b 2, h 1000: unseen -> 1 + 2 = 3; 1000 s seen -> 1 + 2*1000/2000 = 2
    assert c.uncertainty(0, 2.0, 1000.0) == pytest.approx(3.0)
    assert c.uncertainty(1000, 2.0, 1000.0) == pytest.approx(2.0)
    assert c.uncertainty(10**9, 2.0, 1000.0) == pytest.approx(1.0, abs=1e-5)


def test_the_update_is_k_u_s_times_g_minus_expected():
    # Two players, the home team: 3000 s and 1800 s -> shares s 0.625, 0.375.
    home = [line(1, 10, 3000, fga=50), line(2, 10, 1800, fga=50)]
    away = [line(3, 20, 4800, fga=100)]
    g = game(1, (10, home), (20, away), scores=(100, 100))  # tie: both actual 0
    params = dataclasses.replace(
        STARTING_PARAMS, weights={"pts": 0.0}, k=10.0, home_edge=40.0, uncertainty_b=0.0
    )
    update = c.game_updates(
        g,
        ratings={1: 1500.0, 2: 1500.0, 3: 1500.0},
        seen={1: 0, 2: 0, 3: 0},
        baseline=0.0,
        params=params,
    )
    # G = 0 for everyone (no weights, tie). Expected for home = 0 + 40 edge.
    # Delta_i = K * u * s_i * (0 - 40): 10 * 1 * 0.625 * -40 = -250 ; -150
    assert update.changes[1] == pytest.approx(-250.0)
    assert update.changes[2] == pytest.approx(-150.0)
    # Away: expected -40, delta = 10 * 1.0 * (0 + 40) = +400.
    assert update.changes[3] == pytest.approx(400.0)


def test_a_neutral_floor_gives_no_home_edge():
    g = game(
        1,
        (10, five(10, 1, fga=20)),
        (20, five(20, 6, fga=20)),
        scores=(100, 100),
        game_type="cup-final",
    )
    params = dataclasses.replace(STARTING_PARAMS, weights={"pts": 0.0}, uncertainty_b=0.0)
    update = c.game_updates(
        g, {n: 1500.0 for n in range(1, 11)}, dict.fromkeys(range(1, 11), 0), 0.0, params
    )
    assert all(v == pytest.approx(0.0) for v in update.changes.values())


def test_a_teams_changes_sum_to_k_times_actual_minus_expected_margin():
    rng = random.Random(7)
    for trial in range(200):
        g = random_game(rng, trial + 1, "1979-80", (10, 20))
        ratings = {x.player_id: 1500.0 + rng.uniform(-200, 200) for x in g.lines}
        params = dataclasses.replace(
            STARTING_PARAMS,
            k=rng.uniform(1, 30),
            home_edge=rng.uniform(0, 120),
            uncertainty_b=0.0,
            margin_cap=rng.choice([None, 12.0]),
        )
        update = c.game_updates(g, ratings, dict.fromkeys(ratings, 0), baseline=0.0, params=params)

        margin = g.home_score - g.away_score
        if params.margin_cap is not None:
            margin = max(-params.margin_cap, min(params.margin_cap, margin))
        strength = {team: _mean(g, team, ratings) for team in (g.home_team_id, g.away_team_id)}
        for team, sign in ((g.home_team_id, 1), (g.away_team_id, -1)):
            other = g.away_team_id if team == g.home_team_id else g.home_team_id
            actual = sign * margin * 28.6
            expected = strength[team] - strength[other] + sign * params.home_edge
            total = sum(update.changes[x.player_id] for x in g.lines if x.team_id == team)
            assert total == pytest.approx(params.k * (actual - expected), rel=1e-9, abs=1e-6)


def _mean(g, team, ratings):
    lines = [x for x in g.lines if x.team_id == team]
    seconds = sum(x.seconds for x in lines)
    return sum(ratings[x.player_id] * x.seconds for x in lines) / seconds

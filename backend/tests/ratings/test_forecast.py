"""lineup_probability, projected_lineup and Replayer.forecast (RATINGS-001)."""

from __future__ import annotations

import dataclasses

import pytest

from app.ratings.forecast import lineup_probability, projected_lineup
from app.ratings.params import STARTING_PARAMS
from app.ratings.replay import Replayer, replay
from tests.ratings.support import game, line

PARAMS = dataclasses.replace(
    STARTING_PARAMS, weights={"pts": 0.1}, projection_games=3, home_edge=100.0
)


def test_equal_lineups_give_the_home_edge_probability():
    p = lineup_probability([(1500.0, 2400)], [(1500.0, 2400)], PARAMS)
    # 1 / (1 + 10 ** (-100 / 400))
    assert p == pytest.approx(0.640065, abs=1e-6)


def test_a_lineup_is_the_seconds_weighted_mean_of_its_ratings():
    home = [(1600.0, 1800), (1400.0, 1200)]  # (1600*1800 + 1400*1200) / 3000 = 1520
    away = [(1500.0, 3000)]
    p = lineup_probability(home, away, PARAMS)
    # exponent: -(1520 + 100 - 1500) / 400 = -0.3
    assert p == pytest.approx(1 / (1 + 10**-0.3))


def test_a_neutral_floor_has_no_home_edge():
    assert lineup_probability([(1500.0, 1)], [(1500.0, 1)], PARAMS, neutral=True) == pytest.approx(
        0.5
    )


def _history():
    def g(number, p1_seconds, p2_seconds):
        lines_home = [line(1, 10, p1_seconds, fga=10)] if p1_seconds else []
        lines_home += [line(2, 10, p2_seconds, fga=10)] if p2_seconds else []
        return game(
            number, (10, lines_home or [line(9, 10, 60)]), (20, [line(5, 20, 2400, fga=20)])
        )

    return [g(1, 2400, 0), g(2, 0, 100), g(3, 1000, 600), g(4, 3000, 0)]


def test_a_projected_lineup_is_each_players_mean_seconds_over_the_last_n_games_with_zeros():
    run = replay(_history(), PARAMS)
    upcoming = game(5, (10, []), (20, []))
    lineup = dict(projected_lineup(10, upcoming, run, PARAMS))
    # last 3 games before game 5 are games 2, 3, 4
    assert lineup[1] == pytest.approx((0 + 1000 + 3000) / 3)
    assert lineup[2] == pytest.approx((100 + 600 + 0) / 3)
    assert 5 not in lineup  # the other team's player
    assert 9 not in lineup  # not among the last three games


def test_a_projected_lineup_reads_only_games_before_the_one_forecast():
    run = replay(_history(), PARAMS)
    before_three = game(3, (10, []), (20, []))
    lineup = dict(projected_lineup(10, before_three, run, PARAMS))
    assert lineup[1] == pytest.approx((2400 + 0) / 2)  # games 1 and 2 only


def test_the_replayers_forecast_needs_a_history_and_never_reads_the_game_result():
    replayer = Replayer(PARAMS)
    first = _history()[0]
    assert replayer.forecast(first) is None  # no recent minutes for either team
    for played in _history()[:3]:
        replayer.step(played)
    upcoming_win = dataclasses.replace(_history()[3], home_score=150, away_score=60)
    upcoming_loss = dataclasses.replace(_history()[3], home_score=60, away_score=150)
    p = replayer.forecast(upcoming_win)
    assert p is not None and 0.0 < p < 1.0
    assert replayer.forecast(upcoming_loss) == p
    # forecasting never changes the replay
    assert len(replayer.run.players[1]) == 2

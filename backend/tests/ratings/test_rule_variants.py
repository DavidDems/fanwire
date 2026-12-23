"""Rule variants for the rating experiments (track 57), each off by default.

`anchor`, `deviation_scale` and `reliability_minutes` change how a game's G is
made from the box score and the team's margin. Their defaults reproduce the
committed rule exactly, so the fitted constants stay valid.
"""

from __future__ import annotations

import dataclasses

import pytest

from app.ratings import computation as c
from app.ratings.params import STARTING_PARAMS
from tests.ratings.support import five, game, line

PTS = dataclasses.replace(STARTING_PARAMS, weights={"pts": 1.0})
FULL = 2880  # a 48-minute game, in seconds


def _game(home_pts=(30, 10, 0, 0, 0), seconds=(FULL,) * 5):
    """Home wins 100-90 on 100 possessions: net +10 per 100, pts weighted 1."""
    home = [line(n + 1, 10, seconds[n], fga=20, pts=home_pts[n]) for n in range(5)]
    return game(1, (10, home), (20, five(20, 6, fga=20)), scores=(100, 90))


def _g(params, **kwargs):
    return c.performance_scores(_game(**kwargs), 0.0, params).g


def test_the_defaults_are_the_committed_rule():
    assert STARTING_PARAMS.anchor == 1.0
    assert STARTING_PARAMS.deviation_scale == 1.0
    assert STARTING_PARAMS.reliability_minutes == 0.0


def test_the_defaults_change_no_g():
    explicit = dataclasses.replace(PTS, anchor=1.0, deviation_scale=1.0, reliability_minutes=0.0)

    assert _g(explicit) == _g(PTS)


def test_anchor_0_leaves_the_box_score_alone_and_the_team_mean_is_not_the_margin():
    g = _g(dataclasses.replace(PTS, anchor=0.0))

    assert g[1] == pytest.approx(30.0)  # raw: 100 * 30 / (1 * 100)
    assert sum(g[n] for n in (1, 2, 3, 4, 5)) / 5 == pytest.approx(8.0)  # not +10


def test_anchor_half_moves_the_team_half_way_to_its_margin():
    g = _g(dataclasses.replace(PTS, anchor=0.5))

    assert sum(g[n] for n in (1, 2, 3, 4, 5)) / 5 == pytest.approx(9.0)  # raw 8, margin 10
    assert g[1] - g[3] == pytest.approx(30.0)  # the gap between players is kept


def test_deviation_scale_2_doubles_each_players_gap_to_his_team_and_keeps_the_anchor():
    g = _g(dataclasses.replace(PTS, deviation_scale=2.0))

    assert g[1] - g[3] == pytest.approx(60.0)
    assert sum(g[n] for n in (1, 2, 3, 4, 5)) / 5 == pytest.approx(10.0)  # still the margin


def test_reliability_shrinks_a_full_game_players_gap_by_share_over_share_plus_m():
    g = _g(dataclasses.replace(PTS, reliability_minutes=1.0))  # share 1 -> 1 / (1 + 1)

    assert g[1] - g[3] == pytest.approx(15.0)
    assert sum(g[n] for n in (1, 2, 3, 4, 5)) / 5 == pytest.approx(10.0)


def test_reliability_pulls_a_low_minute_players_game_toward_his_teams_mean_more():
    # Players 1 and 2 score at the same rate per minute (32 in a full game, 8 in a
    # quarter of it); player 2 plays a quarter of the minutes.
    minutes = (FULL, FULL // 4, FULL, FULL, FULL)
    pts = (32, 8, 0, 0, 0)
    off = _g(PTS, home_pts=pts, seconds=minutes)
    on = _g(dataclasses.replace(PTS, reliability_minutes=0.5), home_pts=pts, seconds=minutes)

    team_mean = sum(on[n] * s for n, s in zip((1, 2, 3, 4, 5), minutes, strict=True)) / sum(minutes)
    assert abs(on[2] - team_mean) < abs(on[1] - team_mean)
    assert abs(on[2] - team_mean) < abs(off[2] - team_mean)


@pytest.mark.parametrize(
    "variant",
    [
        {"deviation_scale": 1.7},
        {"reliability_minutes": 0.4},
        {"deviation_scale": 0.6, "reliability_minutes": 0.2},
    ],
)
def test_with_the_full_anchor_a_teams_seconds_weighted_mean_g_is_its_margin(variant):
    minutes = (FULL, FULL // 2, FULL, FULL // 3, FULL)
    g = _g(dataclasses.replace(PTS, **variant), home_pts=(30, 12, 4, 20, 0), seconds=minutes)

    mean = sum(g[n] * s for n, s in zip((1, 2, 3, 4, 5), minutes, strict=True)) / sum(minutes)
    assert mean == pytest.approx(10.0)

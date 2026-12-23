"""`forecast_temperature` (track 57): a shrink on the lineup forecast's log-odds.

1.0 is the committed forecast. Below 1 pulls every probability toward one half, a
fix for a forecast that is too sure of big favourites; it never moves a rating.
"""

from __future__ import annotations

import dataclasses

import pytest

from app.ratings.forecast import lineup_probability
from app.ratings.params import STARTING_PARAMS

HOME = [(1700.0, 2400.0), (1500.0, 2400.0)]
AWAY = [(1500.0, 2400.0), (1400.0, 2400.0)]


def test_the_default_temperature_is_the_committed_forecast():
    assert STARTING_PARAMS.forecast_temperature == 1.0


def test_half_temperature_halves_the_gap_in_elo():
    # HOME averages 1600, AWAY 1450: a 150-point gap (no home edge). Half temperature
    # forecasts as a 75-point gap: 1 / (1 + 10 ** (-75 / 400)).
    halved = dataclasses.replace(STARTING_PARAMS, home_edge=0.0, forecast_temperature=0.5)

    assert lineup_probability(HOME, AWAY, halved) == pytest.approx(1 / (1 + 10 ** (-75 / 400)))


def test_a_lower_temperature_pulls_a_favourite_toward_one_half():
    cold = dataclasses.replace(STARTING_PARAMS, forecast_temperature=0.6)

    assert (
        0.5 < lineup_probability(HOME, AWAY, cold) < lineup_probability(HOME, AWAY, STARTING_PARAMS)
    )


def test_an_even_game_stays_at_one_half_whatever_the_temperature():
    even = dataclasses.replace(STARTING_PARAMS, home_edge=0.0, forecast_temperature=0.4)

    assert lineup_probability(HOME, HOME, even) == pytest.approx(0.5)

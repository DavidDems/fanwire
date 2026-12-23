"""RatingParams and DEFAULT_PARAMS (RATINGS-001): every constant is a field."""

from __future__ import annotations

import dataclasses

import pytest

from app.ratings import params
from app.ratings.params import DEFAULT_PARAMS, STARTING_PARAMS, STAT_NAMES, RatingParams

DESIGN_FIELDS = {
    "weights",
    "k",
    "home_edge",
    "r0",
    "carryover",
    "uncertainty_b",
    "uncertainty_h",
    "provisional_seconds",
    "margin_cap",
    "spread_rescale",
    "projection_games",
}
# Track 57's experiments: rule variants, off at their defaults (the committed rule).
EXPERIMENT_FIELDS = {"anchor", "deviation_scale", "reliability_minutes", "forecast_temperature"}


def test_every_constant_of_the_design_is_a_field():
    assert {f.name for f in dataclasses.fields(RatingParams)} == DESIGN_FIELDS | EXPERIMENT_FIELDS


def test_the_params_are_frozen():
    with pytest.raises(dataclasses.FrozenInstanceError):
        DEFAULT_PARAMS.k = 5.0  # type: ignore[misc]


def test_there_is_a_weight_for_every_box_score_stat_and_only_those():
    assert STAT_NAMES == (
        "fgm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb", "ast", "stl", "blk", "tov", "pf", "pts",
    )  # fmt: skip
    assert set(DEFAULT_PARAMS.weights) == set(STAT_NAMES)


def test_the_starting_values_are_the_designs_and_never_fitted():
    assert STARTING_PARAMS.margin_cap is None
    assert STARTING_PARAMS.spread_rescale is False
    assert params.STARTING_PARAMS == RatingParams()

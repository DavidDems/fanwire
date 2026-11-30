"""PREDICTIONS-003: ScoringRule and ADR 0038 item 2's points table.

app.predictions.scoring.FlatPlusUpsetBonus: 10 points, plus
round(20 x (0.5 - p)) half up with Decimal, capped at 10, when p < 0.5;
10 when p is None or p >= 0.5. SCORING_RULE is the one instance callers use.
"""

from __future__ import annotations

import abc
from decimal import Decimal

import pytest

from app.predictions.scoring import SCORING_RULE, FlatPlusUpsetBonus, ScoringRule

# The task's table, column by column (p -> points).
_TABLE = [
    (None, 10),
    ("1.0000", 10),
    ("0.9999", 10),
    ("0.5000", 10),
    ("0.4999", 10),
    ("0.4751", 10),
    ("0.4750", 11),
    ("0.4749", 11),
    ("0.4500", 11),
    ("0.4250", 12),
    ("0.4000", 12),
    ("0.3500", 13),
    ("0.3000", 14),
    ("0.2500", 15),
    ("0.2000", 16),
    ("0.1000", 18),
    ("0.0251", 19),
    ("0.0250", 20),
    ("0.0000", 20),
]


@pytest.mark.parametrize(("p", "points"), _TABLE, ids=[str(p) for p, _ in _TABLE])
def test_the_points_table(p, points):
    result = SCORING_RULE.points_if_correct(None if p is None else Decimal(p))
    assert result == points
    assert type(result) is int


@pytest.mark.parametrize(("p", "points"), _TABLE, ids=[str(p) for p, _ in _TABLE])
def test_a_fresh_flat_plus_upset_bonus_scores_the_same(p, points):
    assert FlatPlusUpsetBonus().points_if_correct(None if p is None else Decimal(p)) == points


@pytest.mark.parametrize("p", ["-0.0001", "-1", "1.0001", "2"])
def test_a_probability_outside_zero_to_one_is_a_value_error(p):
    with pytest.raises(ValueError):
        SCORING_RULE.points_if_correct(Decimal(p))


@pytest.mark.parametrize("p", [0.3, 0.5, 0.7, 0.0, 1.0])
def test_a_float_is_a_type_error(p):
    with pytest.raises(TypeError):
        SCORING_RULE.points_if_correct(p)  # type: ignore[arg-type]


def test_scoring_rule_is_an_abstract_strategy():
    assert issubclass(ScoringRule, abc.ABC)
    assert "points_if_correct" in ScoringRule.__abstractmethods__
    with pytest.raises(TypeError):
        ScoringRule()  # type: ignore[abstract]


def test_the_one_instance_is_a_flat_plus_upset_bonus():
    assert isinstance(SCORING_RULE, FlatPlusUpsetBonus)
    assert isinstance(SCORING_RULE, ScoringRule)
    assert issubclass(FlatPlusUpsetBonus, ScoringRule)

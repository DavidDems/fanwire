"""EVENTS-025: the plus-minus rule of app.events.dataset (ADR 0058).

The NBA records a player's plus-minus only from 1996-97; the Kaggle file
holds 0.0 (never blank) on every line before that. So the rule is by season,
not by value: before PLUS_MINUS_FIRST_SEASON_START every line is None
whatever the file says, from it a blank is None and anything else the whole
number. The loader's floor is still 2003-04 in this unit, so no pre-1996 game
can be loaded; the rule is tested through the pure function.
"""

from __future__ import annotations

import pytest

from app.events import dataset
from app.events.dataset import DatasetError


def test_the_first_season_with_a_recorded_plus_minus_is_1996_97():
    assert dataset.PLUS_MINUS_FIRST_SEASON_START == 1996


@pytest.mark.parametrize("value", ["", "   ", "0", "0.0", "7", "-4.0", "abc", "1.5"])
@pytest.mark.parametrize("season_start", [1979, 1990, 1995])
def test_before_1996_every_value_is_not_recorded(value, season_start):
    assert dataset.plus_minus_value(value, season_start, "line 1") is None


@pytest.mark.parametrize("value", ["", " ", "   "])
@pytest.mark.parametrize("season_start", [1996, 2003, 2025])
def test_a_blank_from_1996_is_not_recorded(value, season_start):
    assert dataset.plus_minus_value(value, season_start, "line 1") is None


@pytest.mark.parametrize(
    ("value", "expected"),
    [("-4.0", -4), ("0", 0), ("0.0", 0), ("7", 7), ("12.0", 12), ("-15", -15)],
)
@pytest.mark.parametrize("season_start", [1996, 1997, 2024])
def test_from_1996_a_number_is_the_whole_number(value, expected, season_start):
    result = dataset.plus_minus_value(value, season_start, "line 1")

    assert result == expected
    assert type(result) is int


@pytest.mark.parametrize("value", ["abc", "1.5", "--3", "nan"])
def test_a_malformed_value_from_1996_is_a_dataset_error_naming_what(value):
    with pytest.raises(DatasetError) as raised:
        dataset.plus_minus_value(value, 1996, "game 22400001 plusMinusPoints")

    assert "game 22400001 plusMinusPoints" in str(raised.value)

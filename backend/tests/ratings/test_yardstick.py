"""The outside yardstick for the rating experiments (track 57): do a season's
top-rated players match the players the league's awards named?

Pure functions over {player: (end rating, seconds)} and sets of award winners.
"""

from __future__ import annotations

import pytest

from scripts.ratings_yardstick import award_percentile, decade_shares, hit_rate, season_top

MINUTE = 60


def test_season_top_orders_by_end_rating_and_drops_players_under_the_minutes_floor():
    rows = {1: (1900.0, 2000 * MINUTE), 2: (2100.0, 100 * MINUTE), 3: (1800.0, 1500 * MINUTE)}

    assert season_top(rows, min_seconds=1000 * MINUTE) == [1, 3]


def test_hit_rate_is_the_share_of_the_top_n_the_awards_named():
    assert hit_rate([1, 2, 3, 4], {1, 3, 9}, n=4) == pytest.approx(0.5)
    assert hit_rate([1, 2, 3, 4], {1, 3, 9}, n=2) == pytest.approx(0.5)
    assert hit_rate([1, 2], {9}, n=2) == 0.0


def test_hit_rate_of_fewer_players_than_n_uses_the_players_there_are():
    assert hit_rate([1, 2], {1}, n=20) == pytest.approx(0.5)
    assert hit_rate([], {1}, n=20) == 0.0


def test_award_percentile_is_1_for_the_top_ranked_and_near_0_for_the_last():
    ranking = [10, 20, 30, 40]  # best first

    assert award_percentile(ranking, {10}) == pytest.approx(1.0)
    assert award_percentile(ranking, {40}) == pytest.approx(0.0)
    assert award_percentile(ranking, {10, 40}) == pytest.approx(0.5)


def test_award_percentile_ignores_winners_who_did_not_qualify_for_the_ranking():
    assert award_percentile([1, 2, 3], {1, 99}) == pytest.approx(1.0)
    assert award_percentile([1, 2, 3], {99}) is None


def test_decade_shares_sum_to_1_and_name_the_largest():
    shares = decade_shares({"1980s": 11, "1990s": 16, "2020s": 37, "2010s": 36})

    assert sum(shares.values()) == pytest.approx(1.0)
    assert max(shares, key=shares.__getitem__) == "2020s"
    assert shares["2020s"] == pytest.approx(0.37)

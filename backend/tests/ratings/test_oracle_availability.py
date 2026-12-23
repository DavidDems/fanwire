"""The availability oracle (track 57): a forecast whose lineup is cut to the
players who actually played. It bounds what an announced active list could add."""

from __future__ import annotations

from scripts.ratings_oracle import restrict_to_played


def test_only_the_players_who_played_stay_in_the_projection_with_their_minutes():
    projection = [(1, 2000.0), (2, 1500.0), (3, 10.0)]

    assert restrict_to_played(projection, {1, 3}) == [(1, 2000.0), (3, 10.0)]


def test_a_projection_that_would_be_empty_is_kept_whole():
    projection = [(1, 2000.0), (2, 1500.0)]

    assert restrict_to_played(projection, {9}) == projection
    assert restrict_to_played([], {1}) == []

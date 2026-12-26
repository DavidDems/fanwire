"""PREDICTIONS-005: GET /predictions/users/{user_id}/record?season=.

404 {"detail": "User not found"} for an unknown or deactivated user (the
users module's get_public_profiles). Otherwise settled picks only: won,
lost and voided are status counts, points the ledger's sum, accuracy
won / (won + lost) or null, and vs_model the user's record and our
prediction's {won, lost, model_won, model_lost} over the same settled picks,
every one with a model_prob. An open pick is never counted, whoever asks.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from tests.predictions import support

_NOT_FOUND = {"detail": "User not found"}
_NO_COMPARISON = {"won": 0, "lost": 0, "model_won": 0, "model_lost": 0}
_ZERO = {
    "won": 0,
    "lost": 0,
    "voided": 0,
    "points": 0,
    "accuracy": None,
    "vs_model": _NO_COMPARISON,
}


@pytest.fixture()
def prediction(reads_world) -> int:
    return support.add_prediction(
        reads_world.engine,
        model_id=reads_world.model_id,
        nba_game_id=22600701,
        home=reads_world.home,
        away=reads_world.away,
        tipoff_at=datetime(2027, 1, 16, 0, 30, tzinfo=UTC),
        home_win_prob="0.5000",
    )


def _record(api, user_id: int, query: str = "", **kwargs):
    url = f"/predictions/users/{user_id}/record{'?' + query if query else ''}"
    response = api.get(url, **kwargs)
    assert response.status_code == 200, response.text
    return response.json()


def _add(world, user, **kwargs) -> None:
    support.add_record(world.engine, user_id=user.id, team_id=world.home, **kwargs)


def test_an_unknown_user_is_404(reads_world, reads_api):
    response = reads_api.get("/predictions/users/987654/record")
    assert response.status_code == 404
    assert response.json() == _NOT_FOUND


def test_a_deactivated_user_is_404_even_with_settled_picks(reads_world, reads_api):
    gone = support.add_member(reads_world.engine, "gone", deactivated=True)
    _add(reads_world, gone, won=3, lost=1)
    response = reads_api.get(f"/predictions/users/{gone.id}/record")
    assert response.status_code == 404
    assert response.json() == _NOT_FOUND


def test_a_user_with_no_picks_has_a_zero_record(reads_world, reads_api):
    user = support.add_member(reads_world.engine, "fresh")
    assert _record(reads_api, user.id) == _ZERO


def test_settled_picks_only(reads_world, reads_api):
    user = support.add_member(reads_world.engine, "fan")
    _add(reads_world, user, won=3, lost=2, void=1, open_=4)
    assert _record(reads_api, user.id) == {
        "won": 3,
        "lost": 2,
        "voided": 1,
        "points": 30,
        "accuracy": 0.6,
        "vs_model": _NO_COMPARISON,
    }


def test_accuracy_is_rounded_to_4_places(reads_world, reads_api):
    user = support.add_member(reads_world.engine, "fan")
    _add(reads_world, user, won=2, lost=1)
    assert _record(reads_api, user.id)["accuracy"] == 0.6667


def test_accuracy_is_null_with_no_won_or_lost_pick(reads_world, reads_api):
    user = support.add_member(reads_world.engine, "fan")
    _add(reads_world, user, void=2, open_=3)
    record = _record(reads_api, user.id)
    assert record["accuracy"] is None
    assert record["voided"] == 2
    assert (record["won"], record["lost"], record["points"]) == (0, 0, 0)


def test_points_are_the_ledgers_sum(reads_world, reads_api):
    user = support.add_member(reads_world.engine, "fan")
    _add(reads_world, user, won=1, points=17)
    (reversed_pick,) = support.add_picks(
        reads_world.engine, user_id=user.id, team_id=reads_world.home, status="won", n=1, points=12
    )
    # A correction: the won pick is now lost, and its award is reversed.
    support.add_ledger(reads_world.engine, reversed_pick, -12)
    support.set_status(reads_world.engine, reversed_pick, "lost")
    record = _record(reads_api, user.id)
    assert record["points"] == 17
    assert (record["won"], record["lost"]) == (1, 1)


def test_vs_model_compares_every_settled_pick_with_a_prediction(reads_world, reads_api, prediction):
    user = support.add_member(reads_world.engine, "fan")
    model = {"prediction_id": prediction}
    _add(reads_world, user, won=2, model_prob="0.4000", **model)
    _add(reads_world, user, lost=1, model_prob="0.4999", **model)
    _add(reads_world, user, won=3, lost=1, model_prob="0.5000", **model)
    _add(reads_world, user, won=1, lost=2, model_prob="0.6000", **model)
    _add(reads_world, user, won=4, lost=1)
    _add(reads_world, user, void=2, open_=5, model_prob="0.2000", **model)
    record = _record(reads_api, user.id)
    # At 0.5 the model is on the home side, the side these picks took.
    assert record["vs_model"] == {"won": 6, "lost": 4, "model_won": 5, "model_lost": 5}
    assert (record["won"], record["lost"], record["voided"]) == (10, 5, 2)


def test_season_filters_every_figure(reads_world, reads_api, prediction):
    user = support.add_member(reads_world.engine, "fan")
    old = {"season": "2025-26", "game_date": date(2026, 2, 1)}
    _add(
        reads_world,
        user,
        won=1,
        lost=3,
        void=1,
        model_prob="0.3000",
        prediction_id=prediction,
        **old,
    )
    _add(reads_world, user, won=2, lost=0, points=15)

    assert _record(reads_api, user.id, "season=2025-26") == {
        "won": 1,
        "lost": 3,
        "voided": 1,
        "points": 10,
        "accuracy": 0.25,
        "vs_model": {"won": 1, "lost": 3, "model_won": 3, "model_lost": 1},
    }
    assert _record(reads_api, user.id, "season=2026-27") == {
        "won": 2,
        "lost": 0,
        "voided": 0,
        "points": 30,
        "accuracy": 1.0,
        "vs_model": _NO_COMPARISON,
    }
    everything = _record(reads_api, user.id)
    assert (everything["won"], everything["lost"], everything["points"]) == (3, 3, 40)
    assert _record(reads_api, user.id, "season=2030-31") == _ZERO


def test_the_record_is_the_same_for_every_viewer(reads_world, reads_api):
    user = support.add_member(reads_world.engine, "fan")
    other = support.add_member(reads_world.engine, "other")
    _add(reads_world, user, won=1, lost=1, open_=3)
    guest = _record(reads_api, user.id, as_=None)
    assert _record(reads_api, user.id, as_=user) == guest
    assert _record(reads_api, user.id, as_=other) == guest
    assert (guest["won"], guest["lost"]) == (1, 1)

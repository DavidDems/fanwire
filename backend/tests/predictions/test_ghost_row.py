"""PREDICTIONS-010: the leaderboards' ghost row (`model_row`).

On board=points, for a month or a season and either scope, model_row is the
featured model's record over its final predictions in the period, as if it
had picked every game: home when home_win_prob >= 0.5 (on the Decimal),
else away; won when that side won; points from ScoringRule at that side's
own probability, so never an upset bonus. accuracy is won / (won + lost),
null at 0. A month is the US Eastern date of tipoff_at; a season is the
row's season column. open, void and other models' rows never count. On
board=beat_model model_row is null; with no featured model it is null.
The ghost row is never in `entries`, never changes a rank, is shown whatever
the minimum, and costs exactly one statement per board request.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.predictions import scoring
from tests.predictions import record_support, support

_ZERO = {"points": 0, "won": 0, "lost": 0, "accuracy": None}


def _row(**record) -> dict:
    return {"model_key": "elo-v1", "name": "elo-v1", **record}


def _board(api, query: str, *, as_=None) -> dict:
    response = api.get(f"/predictions/leaderboards?{query}", as_=as_)
    assert response.status_code == 200, response.text
    return response.json()


def _ghost(api, period: str, key: str, *, scope: str = "global", as_=None):
    query = f"board=points&period={period}&key={key}&scope={scope}"
    return _board(api, query, as_=as_)["model_row"]


def _at(year: int, month: int, day: int, hour: int = 0, minute: int = 30) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=UTC)


def _final(world, prob: str, home_won: bool, tipoff_at: datetime, **kwargs) -> None:
    record_support.predict(
        world.engine, world, prob=prob, home_won=home_won, tipoff_at=tipoff_at, **kwargs
    )


def _season_of_predictions(world) -> None:
    """November 2026: won at 0.5000 (home won), lost at 0.30 (home won), won at
    0.70, won on the away side at 0.20 (home lost), and a 03:30Z 1 December
    tip-off (30 November ET) won at 0.60; then a December game won, rows that
    never count, and a 2025-26 row."""
    _final(world, "0.5000", True, _at(2026, 11, 10))
    _final(world, "0.3000", True, _at(2026, 11, 11))
    _final(world, "0.7000", True, _at(2026, 11, 12))
    _final(world, "0.2000", False, _at(2026, 11, 13))
    _final(world, "0.6000", True, _at(2026, 12, 1, 3, 30))
    _final(world, "0.6000", True, _at(2026, 12, 5))
    # Never counted: open, void, and another model's final row.
    engine = world.engine
    record_support.predict(engine, world, prob="0.6000", status="open", tipoff_at=_at(2026, 11, 14))
    record_support.predict(engine, world, prob="0.6000", status="void", tipoff_at=_at(2026, 11, 15))
    other = support.add_model(engine, "elo-old", featured=False)
    _final(world, "0.6000", True, _at(2026, 11, 16), model_id=other)
    # Stored as 2025-26: in that season, not 2026-27.
    _final(world, "0.6000", True, _at(2026, 3, 1), season="2025-26")


_EXPECTED = [
    ("month", "2026-11", _row(points=40, won=4, lost=1, accuracy=0.8)),
    ("month", "2026-12", _row(points=10, won=1, lost=0, accuracy=1.0)),
    ("month", "2026-10", _row(**_ZERO)),
    ("season", "2026-27", _row(points=50, won=5, lost=1, accuracy=0.8333)),
    ("season", "2025-26", _row(points=10, won=1, lost=0, accuracy=1.0)),
]


def test_the_ghost_row_on_global_boards(reads_world, reads_api):
    _season_of_predictions(reads_world)
    viewer = support.add_member(reads_world.engine, "viewer")
    for period, key, expected in _EXPECTED:
        assert _ghost(reads_api, period, key) == expected, (period, key)
        assert _ghost(reads_api, period, key, as_=viewer) == expected, (period, key)


def test_the_ghost_row_on_following_boards(reads_world, reads_api):
    _season_of_predictions(reads_world)
    viewer = support.add_member(reads_world.engine, "viewer")
    for period, key, expected in _EXPECTED:
        assert _ghost(reads_api, period, key, scope="following", as_=viewer) == expected, (
            period,
            key,
        )


# ------------------------------------------------------------- one rule each


def test_exactly_one_half_picks_home(reads_world, reads_api):
    _final(reads_world, "0.5000", True, _at(2027, 1, 10))
    _final(reads_world, "0.5000", False, _at(2027, 2, 10))
    assert _ghost(reads_api, "month", "2027-01") == _row(points=10, won=1, lost=0, accuracy=1.0)
    assert _ghost(reads_api, "month", "2027-02") == _row(points=0, won=0, lost=1, accuracy=0.0)


def test_an_underdog_home_win_is_a_loss_for_0_not_an_upset_bonus(reads_world, reads_api):
    _final(reads_world, "0.3000", True, _at(2027, 1, 10))
    assert _ghost(reads_api, "month", "2027-01") == _row(points=0, won=0, lost=1, accuracy=0.0)


def test_a_correct_pick_at_070_is_worth_10(reads_world, reads_api):
    _final(reads_world, "0.7000", True, _at(2027, 1, 10))
    assert _ghost(reads_api, "month", "2027-01") == _row(points=10, won=1, lost=0, accuracy=1.0)


def test_the_month_is_the_eastern_date_of_the_tipoff(reads_world, reads_api):
    # 03:30Z on 1 December is 22:30 ET on 30 November.
    _final(reads_world, "0.7000", True, _at(2026, 12, 1, 3, 30))
    assert _ghost(reads_api, "month", "2026-11") == _row(points=10, won=1, lost=0, accuracy=1.0)
    assert _ghost(reads_api, "month", "2026-12") == _row(**_ZERO)


def test_open_void_and_other_models_rows_are_not_counted(reads_world, reads_api):
    engine = reads_world.engine
    when = _at(2027, 1, 10)
    record_support.predict(engine, reads_world, prob="0.7000", status="open", tipoff_at=when)
    record_support.predict(engine, reads_world, prob="0.7000", status="void", tipoff_at=when)
    other = support.add_model(engine, "elo-old", featured=False)
    _final(reads_world, "0.7000", True, when, model_id=other)
    assert _ghost(reads_api, "month", "2027-01") == _row(**_ZERO)
    assert _ghost(reads_api, "season", "2026-27") == _row(**_ZERO)


def test_points_come_from_the_scoring_rule_at_the_ghosts_own_p(reads_world, reads_api, monkeypatch):
    seen: list = []

    def spy(self, p):
        seen.append(p)
        return 7

    monkeypatch.setattr(scoring.FlatPlusUpsetBonus, "points_if_correct", spy)
    _season_of_predictions(reads_world)
    row = _ghost(reads_api, "month", "2026-11")
    assert (row["won"], row["lost"], row["points"]) == (4, 1, 28)
    assert seen, "ScoringRule was never called"
    assert all(isinstance(p, Decimal) and p >= Decimal("0.5") for p in seen), seen
    # Home at 0.5000, home at 0.70, away at 1 - 0.20, home at 0.60.
    assert {Decimal("0.5"), Decimal("0.7"), Decimal("0.8"), Decimal("0.6")} <= set(seen)


# ------------------------------------------------------- the board around it


def test_model_row_is_null_on_beat_the_model(reads_world, reads_api):
    _season_of_predictions(reads_world)
    viewer = support.add_member(reads_world.engine, "viewer")
    for scope in ("global", "following"):
        query = f"board=beat_model&period=season&key=2026-27&scope={scope}"
        assert _board(reads_api, query, as_=viewer)["model_row"] is None


def test_model_row_is_null_with_no_featured_model(reads_world, reads_api):
    _season_of_predictions(reads_world)
    record_support.unfeature(reads_world.engine, reads_world.model_id)
    assert _ghost(reads_api, "month", "2026-11") is None
    assert _ghost(reads_api, "season", "2026-27") is None


def _qualify(world, name: str, *, won: int, lost: int):
    user = support.add_member(world.engine, name)
    support.add_record(
        world.engine,
        user_id=user.id,
        team_id=world.home,
        won=won,
        lost=lost,
        game_date=date(2026, 11, 20),
    )
    return user


def test_the_ghost_is_never_an_entry_and_never_moves_a_rank(reads_world, reads_api):
    ann = _qualify(reads_world, "ann", won=5, lost=10)
    _qualify(reads_world, "bob", won=3, lost=12)
    query = "board=points&period=month&key=2026-11"
    before = _board(reads_api, query, as_=ann)

    _season_of_predictions(reads_world)
    after = _board(reads_api, query, as_=ann)

    # The ghost's 40 points sit between ann's 50 and bob's 30.
    assert after["model_row"] == _row(points=40, won=4, lost=1, accuracy=0.8)
    assert after["entries"] == before["entries"]
    assert [(e["user"]["username"], e["rank"]) for e in after["entries"]] == [
        ("ann", 1),
        ("bob", 2),
    ]
    assert after["me"] == before["me"]
    assert after["me"]["rank"] == 1


def test_the_ghost_is_shown_below_the_minimum(reads_world, reads_api):
    # 5 decided games in the month, 6 in the season: under 15 and 50.
    _season_of_predictions(reads_world)
    month = _board(reads_api, "board=points&period=month&key=2026-11")
    season = _board(reads_api, "board=points&period=season&key=2026-27")
    assert (month["minimum"], season["minimum"]) == (15, 50)
    assert month["entries"] == season["entries"] == []
    assert month["model_row"]["won"] + month["model_row"]["lost"] == 5
    assert season["model_row"]["won"] + season["model_row"]["lost"] == 6


# --------------------------------------------------------------- statements

#: The board's statements before the ghost row (PREDICTIONS-005's plan), plus
#: the ghost row's one. Global, signed in below the minimum: rows, email
#: check, the viewer's own row, profiles. Global guest: rows, email check,
#: profiles. Following, the viewer listed: follows, rows, profiles.
_GHOST = 1
_EXPECTED_STATEMENTS = {
    "guest_month": 3 + _GHOST,
    "month": 4 + _GHOST,
    "season": 4 + _GHOST,
    "following": 3 + _GHOST,
}


def _board_counts(api, viewer) -> dict[str, int]:
    counts = {}
    for name, query, as_ in (
        ("guest_month", "board=points&period=month&key=2026-11", None),
        ("month", "board=points&period=month&key=2026-11", viewer),
        ("season", "board=points&period=season&key=2026-27", viewer),
        ("following", "board=points&period=month&key=2026-11&scope=following", viewer),
    ):
        response, count = api.count(f"/predictions/leaderboards?{query}", as_=as_)
        assert response.status_code == 200, response.text
        assert response.json()["model_row"] is not None, name
        counts[name] = count
    return counts


@pytest.mark.parametrize("users", [2, 20])
def test_the_ghost_row_costs_one_statement(reads_world, reads_api, users):
    _season_of_predictions(reads_world)
    # The viewer is below the minimum but has picks in the month.
    viewer = _qualify(reads_world, "viewer", won=2, lost=1)
    for n in range(users):
        user = _qualify(reads_world, f"fan{n:02d}", won=1 + n % 7, lost=14 - n % 7)
        support.follow(reads_world.engine, viewer.id, user.id)
    assert _board_counts(reads_api, viewer) == _EXPECTED_STATEMENTS

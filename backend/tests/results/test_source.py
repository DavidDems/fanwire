"""app.results.source: the ResultsSource protocol and the strict parse of a
balldontlie game object (EVENTS-019, .ai/tasks/EVENTS-019/task.json).

Interface pinned here beyond the criteria's words: `ApiGame` carries
`id`, `tip_off` (the aware datetime parsed from `datetime`),
`status_state`, `home_team` / `visitor_team` as (balldontlie id,
abbreviation) pairs (the shape ids.match_game takes), `home_team_score`,
`visitor_team_score`, `season`, `postseason`, and the 14 line-score fields
under their API names (`home_q1`..`home_ot3`, `visitor_q1`..`visitor_ot3`,
None when absent or null).
"""

from __future__ import annotations

import dataclasses
import inspect
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest

from app.results.source import STATUS_STATES, ApiGame, LayoutDrift, ResultsSource, parse_game
from tests.results.support import bdl_team, quarters, raw_game

# ------------------------------------------------------------------ the protocol


class _FakeSource:
    def __init__(self, games: list[dict[str, Any]]) -> None:
        self._games = games
        self.calls: list[list[date]] = []

    def games(self, dates: Sequence[date]) -> list[dict[str, Any]]:
        self.calls.append(list(dates))
        return list(self._games)


def _all_games(results: ResultsSource, dates: Sequence[date]) -> list[dict[str, Any]]:
    return results.games(dates)


def test_results_source_is_a_protocol_with_one_games_method() -> None:
    assert getattr(ResultsSource, "_is_protocol", False) is True
    members = {
        name
        for name, value in vars(ResultsSource).items()
        if not name.startswith("_") and callable(value)
    }
    assert members == {"games"}
    params = list(inspect.signature(ResultsSource.games).parameters)
    assert params == ["self", "dates"]


def test_a_fake_satisfies_the_protocol() -> None:
    fake = _FakeSource([raw_game()])
    assert _all_games(fake, [date(2027, 1, 5)]) == [raw_game()]
    assert fake.calls == [[date(2027, 1, 5)]]


# ------------------------------------------------------------------ status states


def test_status_states_exact() -> None:
    assert set(STATUS_STATES) == {
        "scheduled",
        "in_progress",
        "final",
        "postponed",
        "canceled",
        "delayed",
        "suspended",
        "abandoned",
        "unknown",
    }


# ------------------------------------------------------------------ a good parse


def test_parse_game_reads_every_required_field() -> None:
    game = parse_game(raw_game(game_id=1001, home_score=120, visitor_score=115))
    assert isinstance(game, ApiGame)
    assert game.id == 1001
    assert game.tip_off == datetime(2027, 1, 6, 0, 30, tzinfo=UTC)
    assert game.tip_off.utcoffset() == timedelta(0)
    assert game.status_state == "final"
    assert game.home_team == (2, "BOS")
    assert game.visitor_team == (20, "NYK")
    assert game.home_team_score == 120
    assert game.visitor_team_score == 115
    assert game.season == 2026
    assert game.postseason is False


def test_api_game_is_frozen() -> None:
    game = parse_game(raw_game())
    assert dataclasses.is_dataclass(game)
    with pytest.raises(AttributeError):
        game.home_team_score = 0  # type: ignore[misc]


def test_parse_game_accepts_an_explicit_offset() -> None:
    game = parse_game(raw_game(when="2027-01-05T19:30:00-05:00"))
    assert game.tip_off == datetime(2027, 1, 6, 0, 30, tzinfo=UTC)
    assert game.tip_off.utcoffset() == timedelta(hours=-5)


def test_parse_game_accepts_z_without_fraction() -> None:
    game = parse_game(raw_game(when="2027-01-06T00:30:00Z"))
    assert game.tip_off == datetime(2027, 1, 6, 0, 30, tzinfo=UTC)


def test_parse_game_without_the_2023_fields() -> None:
    game = parse_game(raw_game())
    for side in ("home", "visitor"):
        for field in ("q1", "q2", "q3", "q4", "ot1", "ot2", "ot3"):
            assert getattr(game, f"{side}_{field}") is None
    assert game.stops_retries is False


def test_parse_game_with_quarter_fields() -> None:
    raw = raw_game(
        **quarters([30, 25, 28, 37], [28, 29, 29, 29], home_ot=[10], visitor_ot=[8]),
        postponed=False,
    )
    game = parse_game(raw)
    assert (game.home_q1, game.home_q2, game.home_q3, game.home_q4) == (30, 25, 28, 37)
    assert (game.visitor_q1, game.visitor_q2, game.visitor_q3, game.visitor_q4) == (
        28,
        29,
        29,
        29,
    )
    assert (game.home_ot1, game.home_ot2, game.home_ot3) == (10, None, None)
    assert (game.visitor_ot1, game.visitor_ot2, game.visitor_ot3) == (8, None, None)


def test_status_is_never_read() -> None:
    for status in ("7:00 pm ET", "Final", "", "garbage ☃", None, 42):
        game = parse_game(raw_game(status=status))
        assert game.is_final is True
    raw = raw_game()
    del raw["status"]
    assert parse_game(raw).is_final is True


def test_unread_fields_may_be_anything() -> None:
    raw = raw_game(date=None, time=None, period=None, extra_field={"x": 1})
    assert parse_game(raw).id == 1001


# ------------------------------------------------------------------ is_final, stops_retries


@pytest.mark.parametrize("state", sorted(STATUS_STATES))
def test_is_final_only_for_final(state: str) -> None:
    assert parse_game(raw_game(status_state=state)).is_final is (state == "final")


@pytest.mark.parametrize("state", sorted(STATUS_STATES))
def test_stops_retries_for_postponed_and_canceled(state: str) -> None:
    expected = state in ("postponed", "canceled")
    assert parse_game(raw_game(status_state=state)).stops_retries is expected


def test_stops_retries_when_postponed_flag_is_true() -> None:
    assert parse_game(raw_game(status_state="scheduled", postponed=True)).stops_retries is True
    assert parse_game(raw_game(status_state="scheduled", postponed=False)).stops_retries is False


def test_overtime_final_with_period_four_keeps_its_overtime() -> None:
    raw = raw_game(
        home_score=124,
        visitor_score=123,
        period=4,
        **quarters([25, 25, 25, 25], [26, 24, 25, 25], home_ot=[10, 8, 6], visitor_ot=[10, 8, 5]),
    )
    game = parse_game(raw)
    assert game.is_final is True
    assert (game.home_ot1, game.home_ot2, game.home_ot3) == (10, 8, 6)
    assert (game.visitor_ot1, game.visitor_ot2, game.visitor_ot3) == (10, 8, 5)
    assert game.home_team_score == 124


# ------------------------------------------------------------------ strictness


_REQUIRED = (
    "id",
    "datetime",
    "status_state",
    "home_team",
    "visitor_team",
    "home_team_score",
    "visitor_team_score",
    "season",
    "postseason",
)


def _drift(raw: dict[str, Any]) -> str:
    with pytest.raises(LayoutDrift) as exc:
        parse_game(raw)
    return str(exc.value)


def test_layout_drift_is_an_exception() -> None:
    assert issubclass(LayoutDrift, Exception)


@pytest.mark.parametrize("field", _REQUIRED)
def test_missing_required_field_names_game_and_field(field: str) -> None:
    raw = raw_game(game_id=4242)
    del raw[field]
    message = _drift(raw)
    assert field in message
    if field != "id":
        assert "4242" in message


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("id", "4242"),
        ("id", 4242.0),
        ("id", None),
        ("datetime", 1736118000),
        ("datetime", None),
        ("status_state", 3),
        ("status_state", None),
        ("home_team", "BOS"),
        ("home_team", None),
        ("visitor_team", ["NYK"]),
        ("home_team_score", "120"),
        ("home_team_score", 120.0),
        ("home_team_score", None),
        ("visitor_team_score", "115"),
        ("season", "2026"),
        ("postseason", "false"),
        ("postseason", 0),
        ("postseason", None),
    ],
)
def test_mistyped_required_field_names_game_and_field(field: str, value: Any) -> None:
    raw = raw_game(game_id=4242)
    raw[field] = value
    message = _drift(raw)
    assert field in message
    if field != "id":
        assert "4242" in message


@pytest.mark.parametrize("side", ["home_team", "visitor_team"])
@pytest.mark.parametrize(
    ("key", "value"),
    [("id", None), ("id", "2"), ("abbreviation", None), ("abbreviation", 2)],
)
def test_team_object_fields_are_strict(side: str, key: str, value: Any) -> None:
    raw = raw_game(game_id=4242)
    raw[side] = {**bdl_team("BOS"), key: value}
    message = _drift(raw)
    assert side in message
    assert "4242" in message


@pytest.mark.parametrize("side", ["home_team", "visitor_team"])
@pytest.mark.parametrize("key", ["id", "abbreviation"])
def test_team_object_missing_key(side: str, key: str) -> None:
    raw = raw_game(game_id=4242)
    team = bdl_team("BOS")
    del team[key]
    raw[side] = team
    message = _drift(raw)
    assert side in message
    assert "4242" in message


@pytest.mark.parametrize(
    "when",
    ["2027-01-05T19:30:00", "2027-01-05T19:30:00.000", "2027-01-05", "not a date", ""],
)
def test_naive_or_unreadable_datetime_is_drift(when: str) -> None:
    message = _drift(raw_game(game_id=4242, when=when))
    assert "datetime" in message
    assert "4242" in message


def test_unknown_status_state_is_drift() -> None:
    message = _drift(raw_game(game_id=4242, status_state="Final"))
    assert "status_state" in message
    assert "4242" in message


@pytest.mark.parametrize(
    "field", ["home_q1", "home_q4", "home_ot1", "home_ot3", "visitor_q2", "visitor_ot2"]
)
def test_mistyped_quarter_field_is_drift(field: str) -> None:
    raw = raw_game(game_id=4242, **quarters([30, 25, 28, 37], [28, 29, 29, 29]))
    raw[field] = "12"
    message = _drift(raw)
    assert field in message
    assert "4242" in message


def test_null_quarter_fields_parse_as_none() -> None:
    raw = raw_game(**quarters([None, None, None, None], [None, None, None, None]))
    game = parse_game(raw)
    assert game.home_q1 is None
    assert game.visitor_q4 is None


def test_mistyped_postponed_is_drift() -> None:
    message = _drift(raw_game(game_id=4242, postponed="yes"))
    assert "postponed" in message
    assert "4242" in message

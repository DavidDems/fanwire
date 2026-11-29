"""The results source's port and the strict parse of one game object
(EVENTS-019, ADR 0047).

ResultsSource is what the scraper reads final scores from; a vendor's
client (app.results.balldontlie) is the Adapter behind it, so the vendor's
JSON stays behind this one method. parse_game reads a balldontlie game
object strictly: a field the scraper needs that is missing or of another
type is LayoutDrift, never a guessed value. `status` is free text
("7:00 pm ET", "Final") and is never read; `status_state` is. Overtime is
read from the ot fields, never inferred from `period`, which can read 4 for
an overtime final. Pure: no network, no file written.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Protocol

STATUS_STATES = frozenset(
    {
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
)
_STOPS_RETRIES = frozenset({"postponed", "canceled"})

# The 2023+ line-score fields, per side: four quarters, then three overtimes.
PERIOD_FIELDS = ("q1", "q2", "q3", "q4", "ot1", "ot2", "ot3")


class ResultsSource(Protocol):
    def games(self, dates: Sequence[date]) -> list[dict[str, Any]]:
        """Every raw game object the source has for those US Eastern dates,
        all pages."""
        ...


class LayoutDrift(ValueError):
    """A game object that is not the documented shape: a required field
    missing or mistyped, a naive datetime or an unknown status_state."""


@dataclass(frozen=True)
class ApiGame:
    """One balldontlie game as the scraper reads it. Teams are the API's
    (balldontlie id, abbreviation) pairs, the shape ids.match_game takes;
    `tip_off` is aware. The line-score fields are None when absent or null."""

    id: int
    tip_off: datetime
    status_state: str
    home_team: tuple[int, str]
    visitor_team: tuple[int, str]
    home_team_score: int
    visitor_team_score: int
    season: int
    postseason: bool
    postponed: bool | None
    home_q1: int | None
    home_q2: int | None
    home_q3: int | None
    home_q4: int | None
    home_ot1: int | None
    home_ot2: int | None
    home_ot3: int | None
    visitor_q1: int | None
    visitor_q2: int | None
    visitor_q3: int | None
    visitor_q4: int | None
    visitor_ot1: int | None
    visitor_ot2: int | None
    visitor_ot3: int | None

    @property
    def is_final(self) -> bool:
        return self.status_state == "final"

    @property
    def stops_retries(self) -> bool:
        """A game that will not finish on its date: the sweep stops asking."""
        return self.status_state in _STOPS_RETRIES or self.postponed is True

    def periods(self, side: str) -> tuple[int | None, ...]:
        """`side` ("home" or "visitor")'s q1..q4 then ot1..ot3."""
        return tuple(getattr(self, f"{side}_{field}") for field in PERIOD_FIELDS)


def parse_game(raw: dict[str, Any]) -> ApiGame:
    """A raw game object as an ApiGame; LayoutDrift names the game id (when
    readable) and the field."""
    reader = _Reader(raw)
    return ApiGame(
        id=reader.game_id,
        tip_off=reader.tip_off(),
        status_state=reader.status_state(),
        home_team=reader.team("home_team"),
        visitor_team=reader.team("visitor_team"),
        home_team_score=reader.required("home_team_score", int),
        visitor_team_score=reader.required("visitor_team_score", int),
        season=reader.required("season", int),
        postseason=reader.required("postseason", bool),
        postponed=reader.optional("postponed", bool),
        **{
            f"{side}_{field}": reader.optional(f"{side}_{field}", int)
            for side in ("home", "visitor")
            for field in PERIOD_FIELDS
        },
    )


def _is_type(value: Any, kind: type) -> bool:
    """`int` excludes bool (a JSON true is not a score)."""
    if kind is int:
        return isinstance(value, int) and not isinstance(value, bool)
    return isinstance(value, kind)


class _Reader:
    def __init__(self, raw: dict[str, Any]) -> None:
        if not isinstance(raw, dict):
            raise LayoutDrift(f"a game is a {type(raw).__name__}, not an object")
        self._raw = raw
        game_id = raw.get("id")
        self._label = f"game {game_id}" if _is_type(game_id, int) else "a game"
        self.game_id = self.required("id", int)

    def _drift(self, field: str, problem: str) -> LayoutDrift:
        return LayoutDrift(f"{self._label}: {field} {problem}")

    def required(self, field: str, kind: type) -> Any:
        return _value(self._raw, field, kind, field, self._label)

    def optional(self, field: str, kind: type) -> Any:
        value = self._raw.get(field)
        if value is not None and not _is_type(value, kind):
            raise self._drift(field, f"is {value!r}, not a {kind.__name__} or null")
        return value

    def tip_off(self) -> datetime:
        text = self.required("datetime", str)
        try:
            when = datetime.fromisoformat(text)
        except ValueError:
            raise self._drift("datetime", f"{text!r} is not an ISO date and time") from None
        if when.utcoffset() is None:
            raise self._drift("datetime", f"{text!r} has no time zone (Z or an offset)")
        return when

    def status_state(self) -> str:
        state: str = self.required("status_state", str)
        if state not in STATUS_STATES:
            raise self._drift("status_state", f"{state!r} is not a known state")
        return state

    def team(self, side: str) -> tuple[int, str]:
        team = self.required(side, dict)
        return (
            _value(team, "id", int, f"{side}.id", self._label),
            _value(team, "abbreviation", str, f"{side}.abbreviation", self._label),
        )


def _value(source: dict[str, Any], key: str, kind: type, name: str, label: str) -> Any:
    """`source[key]`, which must be present and of `kind`; `name` is how the
    message names it."""
    if key not in source:
        raise LayoutDrift(f"{label}: {name} is missing")
    value = source[key]
    if not _is_type(value, kind):
        raise LayoutDrift(f"{label}: {name} is {value!r}, not a {kind.__name__}")
    return value

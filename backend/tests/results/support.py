"""Shared builders for EVENTS-019's results tests: balldontlie game objects
as the API sends them, schedule rows, the raw store's record shape, fake
HTTP responses and a fake clock; for EVENTS-020's sweep, schedule files
and a recording fake ResultsSource.

Plain functions, not fixtures. Imports only app.results.ids (EVENTS-018,
merged), so a test module importing this one still collects while the
modules under test do not exist yet.
"""

from __future__ import annotations

import copy
import csv
import email.message
import io
import json
import urllib.error
from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Any, Self

from app.results import ids

SEASON = "2026-27"
SECRET = "BDL-SECRET-0123"

BOS = 1610612738
NYK = 1610612752
LAC = 1610612746
MIA = 1610612748
TOR = 1610612761
LAL = 1610612747

_CITY_NAME = {
    "BOS": ("Boston", "Celtics"),
    "NYK": ("New York", "Knicks"),
    "LAC": ("LA", "Clippers"),
    "MIA": ("Miami", "Heat"),
    "TOR": ("Toronto", "Raptors"),
    "LAL": ("Los Angeles", "Lakers"),
}


def bdl_team(abbreviation: str) -> dict[str, Any]:
    """A team object as balldontlie sends it inside a game."""
    team = next(t for t in ids.TEAM_TABLE if t.abbreviation == abbreviation)
    city, name = _CITY_NAME.get(abbreviation, ("City", "Name"))
    return {
        "id": team.bdl_id,
        "conference": "East",
        "division": "Atlantic",
        "city": city,
        "name": name,
        "full_name": f"{city} {name}",
        "abbreviation": abbreviation,
    }


def raw_game(
    game_id: int = 1001,
    when: str = "2027-01-06T00:30:00.000Z",
    home: str = "BOS",
    visitor: str = "NYK",
    home_score: int = 120,
    visitor_score: int = 115,
    status_state: str = "final",
    **extra: Any,
) -> dict[str, Any]:
    """A game object in the documented shape, without the 2023+ quarter
    and `postponed` fields unless `extra` adds them."""
    game: dict[str, Any] = {
        "id": game_id,
        "date": when[:10],
        "season": 2026,
        "status": "Final",
        "status_state": status_state,
        "period": 4,
        "time": "Final",
        "postseason": False,
        "home_team_score": home_score,
        "visitor_team_score": visitor_score,
        "datetime": when,
        "home_team": bdl_team(home),
        "visitor_team": bdl_team(visitor),
    }
    game.update(extra)
    return game


def quarters(
    home: list[int | None],
    visitor: list[int | None],
    home_ot: list[int | None] | None = None,
    visitor_ot: list[int | None] | None = None,
) -> dict[str, int | None]:
    """The 14 line-score fields: four quarters per side, then ot1..ot3
    (null past the overtimes given)."""
    fields: dict[str, int | None] = {}
    for side, qs, ots in (("home", home, home_ot), ("visitor", visitor, visitor_ot)):
        for n, points in enumerate(qs, start=1):
            fields[f"{side}_q{n}"] = points
        padded = list(ots or []) + [None] * (3 - len(ots or []))
        for n, points in enumerate(padded, start=1):
            fields[f"{side}_ot{n}"] = points
    return fields


def schedule_row(
    nba_game_id: int = 22600001,
    tip_off: datetime = datetime(2027, 1, 5, 19, 30),
    home: int | None = BOS,
    away: int | None = NYK,
    **overrides: Any,
) -> ids.ScheduleRow:
    values: dict[str, Any] = {
        "nba_game_id": nba_game_id,
        "tip_off": tip_off,
        "time_tbd": False,
        "home_nba_team_id": home,
        "away_nba_team_id": away,
        "home_team_city": "Boston",
        "home_team_name": "Celtics",
        "away_team_city": "New York",
        "away_team_name": "Knicks",
        "arena_name": "TD Garden",
        "arena_city": "Boston",
        "arena_state": "MA",
        "game_label": "",
        "game_sub_label": "",
        "series_game_number": "",
    }
    values.update(overrides)
    return ids.ScheduleRow(**values)


def schedule_row_json(row: ids.ScheduleRow) -> dict[str, Any]:
    """The record's `schedule_row`: every ScheduleRow field under its own
    name; `tip_off` as "%Y-%m-%d %H:%M:%S" (the schedule file's format),
    `time_tbd` a JSON bool, team ids int or null, the copy fields as text."""
    return {
        "nba_game_id": row.nba_game_id,
        "tip_off": row.tip_off.strftime("%Y-%m-%d %H:%M:%S"),
        "time_tbd": row.time_tbd,
        "home_nba_team_id": row.home_nba_team_id,
        "away_nba_team_id": row.away_nba_team_id,
        "home_team_city": row.home_team_city,
        "home_team_name": row.home_team_name,
        "away_team_city": row.away_team_city,
        "away_team_name": row.away_team_name,
        "arena_name": row.arena_name,
        "arena_city": row.arena_city,
        "arena_state": row.arena_state,
        "game_label": row.game_label,
        "game_sub_label": row.game_sub_label,
        "series_game_number": row.series_game_number,
    }


def record_bytes(row: ids.ScheduleRow, game: dict[str, Any]) -> bytes:
    record = {"nba_game_id": row.nba_game_id, "schedule_row": schedule_row_json(row), "game": game}
    text = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n"
    return text.encode("ascii")


# --------------------------------------------------------------------- fake HTTP


class FakeResponse:
    """What urllib.request.urlopen returns, as far as a client reads it."""

    def __init__(self, body: bytes | dict[str, Any] | list[Any], status: int = 200) -> None:
        self._body = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.status = status
        self.code = status
        self.headers = email.message.Message()
        self.closed = False

    def read(self, *args: object) -> bytes:
        return self._body

    def getcode(self) -> int:
        return self.status

    def close(self) -> None:
        self.closed = True

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def http_error(url: str, code: int, retry_after: str | None = None) -> urllib.error.HTTPError:
    headers = email.message.Message()
    if retry_after is not None:
        headers["Retry-After"] = retry_after
    return urllib.error.HTTPError(url, code, f"status {code}", headers, io.BytesIO(b"{}"))


def page(games: list[dict[str, Any]], next_cursor: int | None = None) -> dict[str, Any]:
    meta: dict[str, Any] = {"per_page": 100}
    if next_cursor is not None:
        meta["next_cursor"] = next_cursor
    return {"data": games, "meta": meta}


class FakeClock:
    """A monotonic clock that only moves when `sleep` is called."""

    def __init__(self, start: float = 1000.0) -> None:
        self.now = start
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        assert seconds >= 0, f"slept a negative time: {seconds}"
        self.sleeps.append(seconds)
        self.now += seconds


class FakeOpener:
    """An injected opener: answers each call with the next scripted outcome
    (a FakeResponse to return or an exception to raise) and records the
    request, its timeout and the fake clock's time."""

    def __init__(self, outcomes: list[Any], clock: FakeClock | None = None) -> None:
        self.outcomes = list(outcomes)
        self.clock = clock
        self.requests: list[Any] = []
        self.timeouts: list[Any] = []
        self.times: list[float] = []

    def __call__(self, request: Any, *args: Any, **kwargs: Any) -> Any:
        assert not args, "the opener's timeout must be passed by keyword"
        self.requests.append(request)
        self.timeouts.append(kwargs.get("timeout"))
        if self.clock is not None:
            self.times.append(self.clock.now)
        assert self.outcomes, "more requests than the test scripted"
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


# ------------------------------------------------- sweep runner (EVENTS-020)

# The real header of LeagueSchedule25_26.csv / LeagueSchedule26_27.csv.
SCHEDULE_HEADER = (
    "gameId",
    "gameDateTimeEst",
    "gameDay",
    "homeTeamId",
    "awayTeamId",
    "homeTeamName",
    "homeTeamCity",
    "awayTeamName",
    "awayTeamCity",
    "arenaName",
    "arenaCity",
    "arenaState",
    "gameLabel",
    "gameSubLabel",
    "gameSubtype",
    "seriesGameNumber",
    "weekNumber",
)


def schedule_csv_row(
    game_id: int, when: str, home: int | None = BOS, away: int | None = NYK
) -> dict[str, str]:
    """One LeagueSchedule row; `when` is the file's naive ET
    "%Y-%m-%d %H:%M:%S" text."""
    return {
        "gameId": str(game_id),
        "gameDateTimeEst": when,
        "gameDay": "Sat",
        "homeTeamId": "" if home is None else str(home),
        "awayTeamId": "" if away is None else str(away),
        "homeTeamName": "Celtics",
        "homeTeamCity": "Boston",
        "awayTeamName": "Knicks",
        "awayTeamCity": "New York",
        "arenaName": "TD Garden",
        "arenaCity": "Boston",
        "arenaState": "MA",
        "gameLabel": "",
        "gameSubLabel": "",
        "gameSubtype": "",
        "seriesGameNumber": "",
        "weekNumber": "12",
    }


def write_schedule_csv(path: Path, rows: list[dict[str, str]]) -> Path:
    """A schedule file at `path` (parents created), with the real header."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=SCHEDULE_HEADER)
        writer.writeheader()
        writer.writerows(rows)
    return path


class FakeSource:
    """A ResultsSource that records every `games` call's dates. `answer` is
    the game objects to return (a deep copy each call), a callable taking
    the dates, or an exception to raise; tests may reassign it between runs."""

    def __init__(self, answer: Any = ()) -> None:
        self.answer = answer
        self.calls: list[list[date]] = []

    def games(self, dates: Sequence[date]) -> list[dict[str, Any]]:
        self.calls.append(list(dates))
        answer = self.answer
        if isinstance(answer, BaseException):
            raise answer
        if callable(answer):
            answer = answer(list(dates))
        return copy.deepcopy(list(answer))

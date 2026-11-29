"""Shared builders for EVENTS-019's results tests: balldontlie game objects
as the API sends them, schedule rows, the raw store's record shape, fake
HTTP responses and a fake clock; for EVENTS-020's sweep, schedule files
and a recording fake ResultsSource; for EVENTS-022, the shadow compare's
store, sweep log and app schedule response (ShadowWorld) and a recording
fake Lambda client.

Plain functions, not fixtures. Imports only merged modules
(app.results.ids, app.results.store, app.events.dataset), so a test module
importing this one still collects while the modules under test do not
exist yet.
"""

from __future__ import annotations

import copy
import csv
import email.message
import io
import json
import urllib.error
from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any, Self
from zoneinfo import ZoneInfo

from app.events import dataset
from app.results import ids
from app.results.store import RawStore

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


# ------------------------------------------- shadow compare (EVENTS-022)

_EASTERN = ZoneInfo("America/New_York")


def _nba_team(abbreviation: str) -> int:
    return next(t.nba_team_id for t in ids.TEAM_TABLE if t.abbreviation == abbreviation)


def team_ref(abbreviation: str) -> dict[str, Any]:
    """A TeamRefOut as the schedule route sends it: the app's own internal
    id (not nba.com's), the team's name and its abbreviation."""
    nba_team_id = _nba_team(abbreviation)
    return {
        "id": sorted(dataset.TEAMS).index(nba_team_id) + 1,
        "name": dataset.TEAMS[nba_team_id].name,
        "abbreviation": abbreviation,
    }


def api_game(
    nba_game_id: int,
    when: datetime,
    home: str = "BOS",
    away: str = "NYK",
    home_score: int | None = 120,
    away_score: int | None = 115,
    status: str = "final",
) -> dict[str, Any]:
    """One ScheduleGameOut as JSON; `when` is the naive US Eastern tip-off,
    as the route sends it. A "scheduled" game has no game_id and no score."""
    final = status == "final"
    return {
        "nba_game_id": nba_game_id,
        "status": status,
        "game_id": nba_game_id % 1000000 + 900000 if final else None,
        "date": when.isoformat(),
        "time_tbd": False,
        "game_type": "regular",
        "label": None,
        "sub_label": None,
        "series_game_number": None,
        "venue": "TD Garden",
        "home_team": team_ref(home),
        "away_team": team_ref(away),
        "home_score": home_score if final else None,
        "away_score": away_score if final else None,
    }


def schedule_response(season: str, games: list[dict[str, Any]]) -> dict[str, Any]:
    """A ScheduleOut as JSON, games by date then nba_game_id."""
    ordered = sorted(games, key=lambda g: (g["date"], g["nba_game_id"]))
    return {"season": season, "games": ordered}


def _evening(day: date) -> datetime:
    return datetime.combine(day, time(19, 30))


class ShadowWorld:
    """Builds, together, what a shadow compare reads: the raw store under
    `data_dir`, the sweeps.jsonl lines (EVENTS-020's shape) and the app's
    schedule response.

    `store_game` puts a Final game in the raw store (tip-off 19:30 ET on
    `day` unless given). `line` appends one sweep line: `seen` are games
    returned not Final (status_state "in_progress"), `written` games
    returned Final and written, `waiting` games due but not returned; the
    line's `due` is all three. `app_final` / `app_scheduled` add a game to
    the app's response.
    """

    def __init__(self, data_dir: Path, season: str = SEASON) -> None:
        self.data_dir = data_dir
        self.season = season
        self.store = RawStore(data_dir)
        self.lines: list[dict[str, Any]] = []
        self.games: list[dict[str, Any]] = []
        self._bdl: dict[int, int] = {}

    def bdl_id(self, nba_game_id: int) -> int:
        return self._bdl.setdefault(nba_game_id, 70000 + len(self._bdl))

    def store_game(
        self,
        nba_game_id: int,
        day: date,
        home: str = "BOS",
        away: str = "NYK",
        home_score: int = 120,
        away_score: int = 115,
        tip_off: datetime | None = None,
    ) -> None:
        tip = tip_off if tip_off is not None else _evening(day)
        utc = tip.replace(tzinfo=_EASTERN).astimezone(UTC)
        row = schedule_row(nba_game_id, tip, home=_nba_team(home), away=_nba_team(away))
        game = raw_game(
            game_id=self.bdl_id(nba_game_id),
            when=utc.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            home=home,
            visitor=away,
            home_score=home_score,
            visitor_score=away_score,
        )
        assert self.store.put(self.season, row, game) is True

    def line(
        self,
        at: str,
        day: date,
        *,
        seen: Sequence[int] = (),
        written: Sequence[int] = (),
        waiting: Sequence[int] = (),
        requested: bool = True,
        mode: str = "sweep",
    ) -> None:
        """`at` is the line's UTC "%Y-%m-%dT%H:%M:%SZ" text."""
        games = [
            {
                "bdl_game_id": self.bdl_id(g),
                "nba_game_id": g,
                "status_state": "in_progress",
                "written": False,
                "problem": None,
            }
            for g in seen
        ] + [
            {
                "bdl_game_id": self.bdl_id(g),
                "nba_game_id": g,
                "status_state": "final",
                "written": True,
                "problem": None,
            }
            for g in written
        ]
        self.lines.append(
            {
                "at": at,
                "mode": mode,
                "day": day.isoformat(),
                "season": self.season,
                "requested": requested,
                "due": [*seen, *written, *waiting],
                "games": games if requested else [],
                "invoked": False,
            }
        )

    def app_final(
        self,
        nba_game_id: int,
        day: date,
        home: str = "BOS",
        away: str = "NYK",
        home_score: int = 120,
        away_score: int = 115,
        tip_off: datetime | None = None,
    ) -> None:
        tip = tip_off if tip_off is not None else _evening(day)
        self.games.append(api_game(nba_game_id, tip, home, away, home_score, away_score))

    def app_scheduled(self, nba_game_id: int, day: date) -> None:
        self.games.append(api_game(nba_game_id, _evening(day), status="scheduled"))

    def sweep_log(self) -> Path:
        """Write the lines to `<data_dir>/sweeps.jsonl` and return its path."""
        path = self.data_dir / "sweeps.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        text = "".join(json.dumps(line, sort_keys=True) + "\n" for line in self.lines)
        with path.open("w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return path

    def schedule(self) -> dict[str, Any]:
        return schedule_response(self.season, self.games)

    def clean_days(self, first: date, per_day: Sequence[int], first_id: int) -> int:
        """One game day per entry of `per_day`, on consecutive dates from
        `first`: that many games stored and matched by the app, each seen
        not Final at 22:00 ET and written at 22:30 ET (lateness 1). Returns
        the next unused nba game id."""
        next_id = first_id
        for offset, count in enumerate(per_day):
            day = first + timedelta(days=offset)
            day_ids = list(range(next_id, next_id + count))
            next_id += count
            for g in day_ids:
                self.store_game(g, day)
                self.app_final(g, day)
            after = (day + timedelta(days=1)).isoformat()
            self.line(f"{after}T03:00:00Z", day, seen=day_ids)
            self.line(f"{after}T03:30:00Z", day, written=day_ids)
        return next_id


# ------------------------------------------- the load switch (EVENTS-022)


class FakeLambda:
    """A recording Lambda client with only `invoke`, by keyword. Each call
    is appended to `calls` (its kwargs) and to `events` as ("lambda",
    "invoke"); while `fail` holds an exception, every call raises it."""

    def __init__(self, events: list[tuple[str, ...]]) -> None:
        self.events = events
        self.calls: list[dict[str, Any]] = []
        self.fail: BaseException | None = None

    def invoke(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        assert not args, "invoke's arguments must be passed by keyword"
        self.events.append(("lambda", "invoke"))
        self.calls.append(dict(kwargs))
        if self.fail is not None:
            raise self.fail
        return {"StatusCode": 202, "Payload": io.BytesIO(b"")}

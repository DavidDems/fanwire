"""The shadow compare (EVENTS-022, ADR 0047 decision 7): is the scraper
proven before it loads?

`compare(store, sweep_log, schedule, season)` is pure: it reads the raw
store, the sweeps.jsonl at `sweep_log` and the app's
`GET /events/seasons/{season}/schedule` body (a ScheduleOut as JSON), and
makes no network call.

- **Compared.** Each stored game whose nba_game_id the app lists with status
  "final" is compared on the teams' abbreviations (the stored nba team ids
  through dataset.TEAMS; the route's team id is the app's own) and both
  scores. A difference is a mismatch. A stored game the app lists
  "scheduled", or not at all, is awaiting Kaggle and not counted.
- **Missing.** An app "final" game on an ET date for which the log shows a
  requested sweep, absent from the store. The route's `date` is naive US
  Eastern, so its date is read as it is, never through UTC.
- **Late.** A compared game's lateness is the number of its date's sweep
  lines after the last one that saw it not Final, up to and including the
  line that wrote it; with no such line, counted from the first line at
  which it was due. More than LATE_AFTER is a failure.
- **Restart.** A failure's time is its write time (a missing game's: its
  date's last sweep line). Game days (distinct ET dates) and games compared
  count only games written after the latest failure; `proven` needs
  PROVEN_GAME_DAYS and PROVEN_GAMES of them.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from app.events.dataset import TEAMS
from app.results.source import parse_game
from app.results.store import RawStore

__all__ = [
    "LATE_AFTER",
    "PROVEN_GAMES",
    "PROVEN_GAME_DAYS",
    "CompareError",
    "CompareReport",
    "LateGame",
    "Mismatch",
    "MissingGame",
    "Score",
    "compare",
]

PROVEN_GAME_DAYS = 14
PROVEN_GAMES = 100
#: A game written more than this many sweeps after it turned Final is late.
LATE_AFTER = 2

_AT_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
_TIP_OFF_FORMAT = "%Y-%m-%d %H:%M:%S"


class CompareError(ValueError):
    """The store and the sweep log disagree about a compared game: no line
    wrote it, or the line that wrote it did not list it due."""


@dataclass(frozen=True)
class Score:
    """One side's view of a game: abbreviations and points."""

    away: str
    away_score: int
    home: str
    home_score: int


@dataclass(frozen=True)
class Mismatch:
    nba_game_id: int
    scraped: Score
    app: Score
    at: datetime


@dataclass(frozen=True)
class MissingGame:
    nba_game_id: int
    day: date
    at: datetime


@dataclass(frozen=True)
class LateGame:
    nba_game_id: int
    sweeps: int
    at: datetime


@dataclass(frozen=True)
class CompareReport:
    """`games_compared` and `game_days` count only games written after
    `restart`, the latest failure's time (None with no failure)."""

    games_compared: int
    awaiting_kaggle: int
    game_days: int
    mismatches: tuple[Mismatch, ...]
    missing: tuple[MissingGame, ...]
    late: tuple[LateGame, ...]
    restart: datetime | None
    proven: bool

    @property
    def failures(self) -> int:
        return len(self.mismatches) + len(self.missing) + len(self.late)


def _at(line: dict[str, Any]) -> datetime:
    return datetime.strptime(line["at"], _AT_FORMAT).replace(tzinfo=UTC)


def _read_log(sweep_log: Path, season: str) -> list[dict[str, Any]]:
    """The season's sweep lines, in the order they were written."""
    lines = [
        json.loads(text) for text in sweep_log.read_text(encoding="utf-8").splitlines() if text
    ]
    return [line for line in lines if line["season"] == season]


def _scraped(record: dict[str, Any]) -> Score:
    row = record["schedule_row"]
    game = parse_game(record["game"])
    return Score(
        away=TEAMS[row["away_nba_team_id"]].abbreviation,
        away_score=game.visitor_team_score,
        home=TEAMS[row["home_nba_team_id"]].abbreviation,
        home_score=game.home_team_score,
    )


def _app(game: dict[str, Any]) -> Score:
    return Score(
        away=game["away_team"]["abbreviation"],
        away_score=game["away_score"],
        home=game["home_team"]["abbreviation"],
        home_score=game["home_score"],
    )


def _entries(line: dict[str, Any], nba_game_id: int) -> list[dict[str, Any]]:
    return [entry for entry in line["games"] if entry["nba_game_id"] == nba_game_id]


def _written(lines: Sequence[dict[str, Any]], nba_game_id: int) -> dict[str, Any]:
    """The line that wrote the game."""
    for line in lines:
        if any(entry["written"] for entry in _entries(line, nba_game_id)):
            return line
    raise CompareError(f"game {nba_game_id} is in the raw store, but no sweeps.jsonl line wrote it")


def _lateness(day_lines: Sequence[dict[str, Any]], written_index: int, nba_game_id: int) -> int:
    """Sweep lines after the last that saw the game not Final (or, with
    none, after the first at which it was due), up to the writing line."""
    before = day_lines[:written_index]
    seen = [
        index
        for index, line in enumerate(before)
        if any(entry["status_state"] != "final" for entry in _entries(line, nba_game_id))
    ]
    if seen:
        return written_index - seen[-1]
    due = [
        index
        for index, line in enumerate(day_lines[: written_index + 1])
        if nba_game_id in line["due"]
    ]
    if not due:
        raise CompareError(f"game {nba_game_id} was written by a sweep that did not list it due")
    return written_index - due[0]


def compare(
    store: RawStore, sweep_log: Path, schedule: dict[str, Any], season: str
) -> CompareReport:
    lines = _read_log(sweep_log, season)
    app_games = {game["nba_game_id"]: game for game in schedule["games"]}
    records = store.records(season)

    mismatches: list[Mismatch] = []
    late: list[LateGame] = []
    compared: list[tuple[datetime, date]] = []
    awaiting = 0
    for record in records:
        nba_game_id = record["nba_game_id"]
        app_game = app_games.get(nba_game_id)
        if app_game is None or app_game["status"] != "final":
            awaiting += 1
            continue
        written = _written(lines, nba_game_id)
        day_lines = [line for line in lines if line["day"] == written["day"]]
        at = _at(written)
        scraped, app = _scraped(record), _app(app_game)
        if scraped != app:
            mismatches.append(Mismatch(nba_game_id, scraped, app, at))
        sweeps = _lateness(day_lines, day_lines.index(written), nba_game_id)
        if sweeps > LATE_AFTER:
            late.append(LateGame(nba_game_id, sweeps, at))
        tip_off = datetime.strptime(record["schedule_row"]["tip_off"], _TIP_OFF_FORMAT)
        compared.append((at, tip_off.date()))

    stored = {record["nba_game_id"] for record in records}
    swept = {line["day"] for line in lines if line["requested"]}
    missing: list[MissingGame] = []
    for nba_game_id, game in sorted(app_games.items()):
        day = datetime.fromisoformat(game["date"]).date()
        if game["status"] == "final" and nba_game_id not in stored and day.isoformat() in swept:
            last = max(_at(line) for line in lines if line["day"] == day.isoformat())
            missing.append(MissingGame(nba_game_id, day, last))

    failure_times = [
        *(item.at for item in mismatches),
        *(item.at for item in missing),
        *(item.at for item in late),
    ]
    restart = max(failure_times) if failure_times else None
    counted = [day for at, day in compared if restart is None or at > restart]
    game_days = len(set(counted))
    return CompareReport(
        games_compared=len(counted),
        awaiting_kaggle=awaiting,
        game_days=game_days,
        mismatches=tuple(mismatches),
        missing=tuple(missing),
        late=tuple(late),
        restart=restart,
        # Every failure is at or before `restart`, so none is counted after it.
        proven=game_days >= PROVEN_GAME_DAYS and len(counted) >= PROVEN_GAMES,
    )

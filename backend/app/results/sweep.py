"""The results scraper's sweep and recheck (EVENTS-020, ADR 0047).

`run_sweep` is started every 30 minutes; inside a sweep window (app.results.
window) it finds the window day's pending games (stored type, due, not in
the raw store, not stopped, fewer than MAX_ATTEMPTS attempts) and, only when
there is one, asks the source for that day once. `run_recheck` asks once for
one day's unwritten, unstopped games, the attempt cap ignored and no attempt
counted; a game it still finds not Final is a reported problem.

Each returned game is parsed (LayoutDrift is that game's problem), matched
to its schedule row and, when Final, put in the raw store (UnmatchedGame and
RawConflict are problems; nothing is written for them). A postponed or
canceled game stops its (game, date) without counting an attempt; every
pending game still unwritten after the call gains one. When anything was
written the season's files are rebuilt.

Under the data directory:
    schedule/<schedule_copy_name(season)>   the schedule copy (read only)
    raw/<season>/<bdl id>.json              the raw store: what is written
    out/<season>/                           write_season's five files
    state/<season>.json                     attempts and stops per "<nba id>@<date>"
    sweeps.jsonl                            one line per in-window or recheck run

A source failure (SourceError) propagates after the run's log line
(`requested` true, no games) and before any state is written: no attempt is
counted, and the next sweep is the retry.

`publish`, when the runner passes it, runs after the state is saved and
before the log line (EVENTS-022): it uploads the season's files and, with
the load switch on, invokes the load. Its result is the line's `invoked`;
without it, or when it raises, the line still logs, `invoked` false. The
sweep itself never invokes anything.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from app.events.dataset import current_season
from app.results import ids
from app.results.balldontlie import SourceError
from app.results.csv_writer import schedule_copy_name, write_season
from app.results.source import LayoutDrift, ResultsSource, parse_game
from app.results.store import RawConflict, RawStore, write_atomically
from app.results.window import due_at, to_et, window_day

MAX_ATTEMPTS = 8

#: The runner's publish step: uploads, maybe invokes; True when it invoked.
Publish = Callable[[], bool]
STILL_NOT_FINAL = "still not Final a day later"


def schedule_dir(data_dir: Path) -> Path:
    """Where the season schedule copies live."""
    return data_dir / "schedule"


def season_out_dir(data_dir: Path, season: str) -> Path:
    """Where write_season leaves the season's five files."""
    return data_dir / "out" / season


def recheck_day(now: datetime, day: date | None) -> date:
    """The day a recheck at `now` targets: `day`, or the day before `now`'s
    ET date."""
    return day if day is not None else to_et(now).date() - timedelta(days=1)


class ScheduleCopyMissing(Exception):
    """The season's schedule copy is not in the data directory."""


@dataclass(frozen=True)
class RunReport:
    """`problems`: one line per game problem; any makes the run exit 1."""

    problems: tuple[str, ...] = ()


@dataclass
class _Outcome:
    """What one source call did to the day's games."""

    written: set[int] = field(default_factory=set)
    status: dict[int, str] = field(default_factory=dict)
    stopped: dict[int, str] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)
    log: list[dict[str, Any]] = field(default_factory=list)


class _Day:
    """One window day's season: its schedule rows, raw store and state."""

    def __init__(self, data_dir: Path, day: date) -> None:
        self.data_dir = data_dir
        self.day = day
        self.season = current_season(day)
        self.schedule_path = schedule_dir(data_dir) / schedule_copy_name(self.season)
        if not self.schedule_path.is_file():
            raise ScheduleCopyMissing(
                f"no schedule copy {self.schedule_path.name} in {self.schedule_path.parent}"
            )
        self.rows = ids.read_schedule(self.schedule_path, self.season).on_date(day)
        self.store = RawStore(data_dir)
        self._state_path = data_dir / "state" / f"{self.season}.json"
        self.state: dict[str, dict[str, Any]] = (
            json.loads(self._state_path.read_text(encoding="utf-8"))
            if self._state_path.is_file()
            else {}
        )

    def key(self, nba_game_id: int) -> str:
        return f"{nba_game_id}@{self.day.isoformat()}"

    def entry(self, nba_game_id: int) -> dict[str, Any]:
        return self.state.setdefault(
            self.key(nba_game_id), {"attempts": 0, "stopped": None, "last_status_state": None}
        )

    def stored_ids(self) -> set[int]:
        return {record["nba_game_id"] for record in self.store.records(self.season)}

    def open_rows(self) -> list[ids.ScheduleRow]:
        """The day's rows neither written nor stopped."""
        stored = self.stored_ids()
        return [
            row
            for row in self.rows
            if row.nba_game_id not in stored
            and self.state.get(self.key(row.nba_game_id), {}).get("stopped") is None
        ]

    def attempts(self, nba_game_id: int) -> int:
        attempts: int = self.state.get(self.key(nba_game_id), {}).get("attempts", 0)
        return attempts

    def fetch(self, source: ResultsSource) -> _Outcome:
        """Ask the source for the day once and handle every returned game."""
        index = ids.ScheduleIndex(self.rows)
        outcome = _Outcome()
        for raw in source.games([self.day]):
            outcome.log.append(self._handle(index, raw, outcome))
        for nba_game_id, stop in outcome.stopped.items():
            self.entry(nba_game_id)["stopped"] = stop
        if outcome.written:
            out_dir = season_out_dir(self.data_dir, self.season)
            out_dir.mkdir(parents=True, exist_ok=True)
            write_season(self.store, self.season, self.schedule_path, out_dir)
        return outcome

    def _handle(
        self, index: ids.ScheduleIndex, raw: dict[str, Any], outcome: _Outcome
    ) -> dict[str, Any]:
        bdl_game_id = raw.get("id") if isinstance(raw, dict) else None
        entry: dict[str, Any] = {
            "bdl_game_id": bdl_game_id,
            "nba_game_id": None,
            "status_state": None,
            "written": False,
            "problem": None,
        }

        def problem(message: str) -> dict[str, Any]:
            entry["problem"] = message
            outcome.problems.append(
                f"{self.day.isoformat()} balldontlie game {bdl_game_id}: {message}"
            )
            return entry

        try:
            game = parse_game(raw)
        except LayoutDrift as exc:
            return problem(f"layout drift: {exc}")
        entry["status_state"] = game.status_state
        try:
            row = ids.match_game(index, game.tip_off, game.home_team, game.visitor_team)
        except ids.UnmatchedGame as exc:
            return problem(f"unmatched: {exc}") if game.is_final else entry
        entry["nba_game_id"] = row.nba_game_id
        outcome.status[row.nba_game_id] = game.status_state
        if game.is_final:
            try:
                written = self.store.put(self.season, row, raw)
            except RawConflict as exc:
                return problem(f"raw conflict: {exc}")
            entry["written"] = written
            if written:
                outcome.written.add(row.nba_game_id)
        elif game.stops_retries:
            outcome.stopped[row.nba_game_id] = (
                "canceled" if game.status_state == "canceled" else "postponed"
            )
        return entry

    def save_state(self) -> None:
        self._state_path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(self.state, sort_keys=True, indent=2) + "\n"
        write_atomically(self._state_path, text.encode("utf-8"))

    def log(
        self,
        now: datetime,
        mode: str,
        due: Sequence[ids.ScheduleRow],
        outcome: _Outcome | None,
        invoked: bool,
    ) -> None:
        line = {
            "at": now.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "mode": mode,
            "day": self.day.isoformat(),
            "season": self.season,
            "requested": outcome is not None,
            "due": [row.nba_game_id for row in due],
            "games": outcome.log if outcome is not None else [],
            "invoked": invoked,
        }
        with (self.data_dir / "sweeps.jsonl").open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(line, sort_keys=True) + "\n")


def _run(
    day_run: _Day,
    now: datetime,
    mode: str,
    source: ResultsSource,
    targets: list[ids.ScheduleRow],
    after: Callable[[_Outcome, set[int]], list[str]],
    publish: Publish | None,
) -> RunReport:
    """Ask once when there are targets, apply `after` (which counts
    attempts or returns extra problems), record the last status of every
    game the state tracks, save the state, publish and log the run."""
    if not targets:
        _publish_and_log(day_run, now, mode, targets, None, publish)
        return RunReport()
    try:
        outcome = day_run.fetch(source)
    except SourceError:
        # Still a sweep that asked: EVENTS-022's lateness counts it. No
        # attempt is counted and the state is untouched.
        day_run.log(now, mode, targets, _Outcome(), invoked=False)
        raise
    unwritten = {row.nba_game_id for row in targets} - outcome.written
    problems = outcome.problems + after(outcome, unwritten)
    for nba_game_id, status_state in outcome.status.items():
        if day_run.key(nba_game_id) in day_run.state:
            day_run.state[day_run.key(nba_game_id)]["last_status_state"] = status_state
    day_run.save_state()
    _publish_and_log(day_run, now, mode, targets, outcome, publish)
    return RunReport(tuple(problems))


def _publish_and_log(
    day_run: _Day,
    now: datetime,
    mode: str,
    due: Sequence[ids.ScheduleRow],
    outcome: _Outcome | None,
    publish: Publish | None,
) -> None:
    """Publish, then log the run's line, which is logged even when
    publishing raises."""
    invoked = False
    try:
        if publish is not None:
            invoked = publish()
    finally:
        day_run.log(now, mode, due, outcome, invoked=invoked)


def run_sweep(
    now: datetime, *, source: ResultsSource, data_dir: Path, publish: Publish | None = None
) -> RunReport:
    """One scheduled sweep at `now`: nothing at all outside the window."""
    day = window_day(now)
    if day is None:
        return RunReport()
    day_run = _Day(data_dir, day)
    pending = [
        row
        for row in day_run.open_rows()
        if due_at(row) <= now and day_run.attempts(row.nba_game_id) < MAX_ATTEMPTS
    ]

    def count_attempts(outcome: _Outcome, unwritten: set[int]) -> list[str]:
        for nba_game_id in unwritten - set(outcome.stopped):
            day_run.entry(nba_game_id)["attempts"] += 1
        return []

    return _run(day_run, now, "sweep", source, pending, count_attempts, publish)


def run_recheck(
    now: datetime,
    *,
    source: ResultsSource,
    data_dir: Path,
    day: date | None = None,
    publish: Publish | None = None,
) -> RunReport:
    """The daily recheck of `day` (default: the day before `now`'s ET date)."""
    target_day = recheck_day(now, day)
    day_run = _Day(data_dir, target_day)
    targets = day_run.open_rows()

    def still_not_final(outcome: _Outcome, unwritten: set[int]) -> list[str]:
        return [
            f"game {nba_game_id} of {target_day.isoformat()}: {STILL_NOT_FINAL} "
            f"(last status {outcome.status.get(nba_game_id, 'not returned')})"
            for nba_game_id in sorted(unwritten - set(outcome.stopped))
        ]

    return _run(day_run, now, "recheck", source, targets, still_not_final, publish)

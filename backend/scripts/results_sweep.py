"""The results scraper's runner (EVENTS-020, ADR 0047), started by the PC's
Task Scheduler: `sweep` every 30 minutes around the clock (app.results.window
decides whether there is work) and `recheck` daily at 10:00 (the previous
ET day, or --date).

Usage, from `backend/`, with RESULTS_DATA_DIR and BALLDONTLIE_API_KEY set:
    python scripts/results_sweep.py sweep
    python scripts/results_sweep.py recheck [--date YYYY-MM-DD]

One run at a time: `<data dir>/run.lock` held for less than 15 minutes means
another run is in progress, and this one exits 0 at once; an older lock was
left by a killed run and is replaced. The lock is removed when the run ends.

Exit codes (Task Scheduler's "Last Run Result"): 0 done or nothing to do;
1 a game problem was reported (one line each on stderr); 2 configuration
(an unset variable or no schedule copy); 3 the source failed. A
configuration or source failure is one line on stderr, never a traceback.
The key is never printed.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from app.results.balldontlie import BalldontlieSource, SourceConfigError, SourceError
from app.results.source import ResultsSource
from app.results.sweep import RunReport, ScheduleCopyMissing, run_recheck, run_sweep

DATA_DIR_VARIABLE = "RESULTS_DATA_DIR"
LOCK_NAME = "run.lock"
LOCK_STALE_AFTER = timedelta(minutes=15)

EXIT_DONE = 0
EXIT_PROBLEM = 1
EXIT_CONFIG = 2
EXIT_SOURCE = 3


class _Locked(Exception):
    """Another run holds a lock younger than LOCK_STALE_AFTER."""


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sweep balldontlie for final scores.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("sweep", help="one scheduled sweep (does nothing outside the window)")
    recheck = commands.add_parser("recheck", help="recheck one day's unwritten games")
    recheck.add_argument("--date", type=date.fromisoformat, metavar="YYYY-MM-DD")
    return parser.parse_args(argv)


@contextmanager
def _lock(data_dir: Path, now: datetime) -> Iterator[None]:
    lock = data_dir / LOCK_NAME
    if lock.exists():
        age = now.timestamp() - lock.stat().st_mtime
        if age < LOCK_STALE_AFTER.total_seconds():
            raise _Locked
        lock.unlink()
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise _Locked from None
    try:
        os.write(fd, f"{os.getpid()}\n".encode("ascii"))
        os.close(fd)
        yield
    finally:
        lock.unlink(missing_ok=True)


def _fail(message: str, code: int) -> int:
    print(f"results run failed: {message}", file=sys.stderr)
    return code


def main(
    argv: list[str] | None = None,
    *,
    now: datetime | None = None,
    source: ResultsSource | None = None,
) -> int:
    args = _parse_args(argv)
    when = now if now is not None else datetime.now(UTC)

    data_dir_text = os.environ.get(DATA_DIR_VARIABLE, "").strip()
    if not data_dir_text:
        return _fail(f"{DATA_DIR_VARIABLE} is not set", EXIT_CONFIG)
    data_dir = Path(data_dir_text)
    if not data_dir.is_dir():
        return _fail(f"{DATA_DIR_VARIABLE} is not a directory: {data_dir}", EXIT_CONFIG)
    if source is None:
        try:
            source = BalldontlieSource.from_environment()
        except SourceConfigError as exc:
            return _fail(str(exc), EXIT_CONFIG)

    report: RunReport
    try:
        with _lock(data_dir, when):
            if args.command == "sweep":
                report = run_sweep(when, source=source, data_dir=data_dir)
            else:
                report = run_recheck(when, source=source, data_dir=data_dir, day=args.date)
    except _Locked:
        print("another results run is in progress")
        return EXIT_DONE
    except ScheduleCopyMissing as exc:
        return _fail(str(exc), EXIT_CONFIG)
    except SourceError as exc:
        return _fail(str(exc), EXIT_SOURCE)

    for problem in report.problems:
        print(problem, file=sys.stderr)
    return EXIT_PROBLEM if report.problems else EXIT_DONE


if __name__ == "__main__":
    sys.exit(main())

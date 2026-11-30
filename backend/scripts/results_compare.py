"""The results scraper's shadow compare (EVENTS-022, ADR 0047 decision 7):
is the scraper proven before the human turns on `--invoke-load`?

Usage, from `backend/`, with RESULTS_DATA_DIR set:
    python scripts/results_compare.py --api-base https://<site>/api [--season YYYY-YY]

Makes exactly one GET of `<api-base>/events/seasons/<season>/schedule`, the
public schedule route, with no credentials, and compares it with the raw
store and `sweeps.jsonl` under RESULTS_DATA_DIR (app.results.compare). The
season defaults to the current season of today's US Eastern date. It
prints, in order: the games compared (and those awaiting Kaggle), the game
days, the mismatches, missing and late games, one line per failure, and
"proven: yes" or "proven: no (...)".

Exit codes: 0 no failure; 1 a mismatch, missing or late game; 2
configuration (RESULTS_DATA_DIR unset or not a directory, no sweeps.jsonl);
3 the API could not be read.

After go-live the app's games come partly from the scraper itself, so this
compare reads back the scraper's own writes; the loader's
SportsDataConflictsAlarm is the check from then on.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.events.dataset import current_season
from app.results.compare import PROVEN_GAME_DAYS, PROVEN_GAMES, CompareReport, Score, compare
from app.results.store import RawStore
from app.results.window import to_et

DATA_DIR_VARIABLE = "RESULTS_DATA_DIR"
SWEEP_LOG_NAME = "sweeps.jsonl"
TIMEOUT_SECONDS = 30
_SEASON = re.compile(r"\d{4}-\d{2}")
_AT_FORMAT = "%Y-%m-%dT%H:%M:%SZ"

EXIT_CLEAN = 0
EXIT_FAILURE = 1
EXIT_CONFIG = 2
EXIT_API = 3

Opener = Callable[..., Any]


class _ApiUnreadable(Exception):
    pass


def _season(text: str) -> str:
    if not _SEASON.fullmatch(text):
        raise argparse.ArgumentTypeError(f"{text!r} is not a season like 2026-27")
    return text


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare the scraper's games with the app's.")
    parser.add_argument("--api-base", required=True, metavar="URL", help="the site's /api base")
    parser.add_argument("--season", type=_season, metavar="YYYY-YY")
    return parser.parse_args(argv)


def _fetch_schedule(url: str, opener: Opener) -> dict[str, Any]:
    request = urllib.request.Request(url, method="GET")
    try:
        with opener(request, timeout=TIMEOUT_SECONDS) as response:
            body = json.loads(response.read())
    except urllib.error.HTTPError as exc:
        raise _ApiUnreadable(f"HTTP {exc.code}") from None
    except (OSError, ValueError) as exc:
        # URLError and TimeoutError are OSErrors; a body that is not JSON
        # is a ValueError.
        raise _ApiUnreadable(type(exc).__name__) from None
    if not isinstance(body, dict) or not isinstance(body.get("games"), list):
        raise _ApiUnreadable("not a schedule response")
    return body


def _side(score: Score) -> str:
    return f"{score.away} {score.away_score} @ {score.home} {score.home_score}"


def _lines(report: CompareReport) -> list[str]:
    lines = [
        f"games compared: {report.games_compared} (awaiting Kaggle: {report.awaiting_kaggle})",
        f"game days: {report.game_days}",
        f"mismatches: {len(report.mismatches)}",
        f"missing: {len(report.missing)}",
        f"late: {len(report.late)}",
    ]
    for mismatch in sorted(report.mismatches, key=lambda item: item.nba_game_id):
        lines.append(
            f"MISMATCH {mismatch.nba_game_id} scraped {_side(mismatch.scraped)}, "
            f"app {_side(mismatch.app)}"
        )
    for missing in sorted(report.missing, key=lambda item: item.nba_game_id):
        lines.append(f"MISSING {missing.nba_game_id} {missing.day.isoformat()}")
    for late in sorted(report.late, key=lambda item: item.nba_game_id):
        lines.append(f"LATE {late.nba_game_id} {late.sweeps} sweeps")
    if report.proven:
        lines.append("proven: yes")
    else:
        since = (
            report.restart.astimezone(UTC).strftime(_AT_FORMAT)
            if report.restart is not None
            else "the first sweep"
        )
        lines.append(
            f"proven: no (needs {PROVEN_GAME_DAYS} game days, {PROVEN_GAMES} games, "
            f"0 failures since {since})"
        )
    return lines


def _fail(message: str, code: int) -> int:
    print(f"results compare failed: {message}", file=sys.stderr)
    return code


def main(
    argv: list[str] | None = None,
    *,
    now: datetime | None = None,
    opener: Opener | None = None,
) -> int:
    args = _parse_args(argv)
    when = now if now is not None else datetime.now(UTC)
    season = args.season if args.season is not None else current_season(to_et(when).date())

    data_dir_text = os.environ.get(DATA_DIR_VARIABLE, "").strip()
    if not data_dir_text:
        return _fail(f"{DATA_DIR_VARIABLE} is not set", EXIT_CONFIG)
    data_dir = Path(data_dir_text)
    if not data_dir.is_dir():
        return _fail(f"{DATA_DIR_VARIABLE} is not a directory: {data_dir}", EXIT_CONFIG)
    sweep_log = data_dir / SWEEP_LOG_NAME
    if not sweep_log.is_file():
        return _fail(f"no {SWEEP_LOG_NAME} in {data_dir}", EXIT_CONFIG)

    url = f"{args.api_base.rstrip('/')}/events/seasons/{season}/schedule"
    try:
        schedule = _fetch_schedule(url, opener if opener is not None else urllib.request.urlopen)
    except _ApiUnreadable as exc:
        return _fail(f"the schedule at {url} could not be read ({exc})", EXIT_API)

    report = compare(RawStore(data_dir), sweep_log, schedule, season)
    for line in _lines(report):
        print(line)
    return EXIT_FAILURE if report.failures else EXIT_CLEAN


if __name__ == "__main__":
    sys.exit(main())

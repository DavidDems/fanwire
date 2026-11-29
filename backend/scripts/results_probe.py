"""The results scraper's first-call probe (EVENTS-019, ADR 0047).

Makes exactly one balldontlie games request for one date (two with
--teams: one GET of the teams path, the games path with its last segment
`games` replaced by `teams`) through BalldontlieSource.from_environment(),
and prints what the unit records in wiki/CodeContext/Modules/0x02e: the
path used, the HTTP status, the number of games, the first game's sorted
keys, whether any game carries `home_q1` and `postponed`, the first game's
raw `datetime`, and with --teams every team's id and abbreviation. It never
prints the key. --out writes the games response's raw JSON to a path
outside the repository.

Usage, from `backend/`, with BALLDONTLIE_API_KEY set by the human:
    python scripts/results_probe.py --date 2025-01-05 --teams [--out C:\\data\\probe.json]

Exits 0 when every request answered 200, else 1.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

from app.results.balldontlie import BalldontlieSource, SourceConfigError, SourceError

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Probe balldontlie's games endpoint once.")
    parser.add_argument("--date", required=True, type=date.fromisoformat, metavar="YYYY-MM-DD")
    parser.add_argument("--teams", action="store_true", help="also GET the teams path once")
    parser.add_argument("--out", type=Path, help="write the games response's JSON here")
    args = parser.parse_args(argv)
    if args.out is not None and args.out.resolve().is_relative_to(_REPO_ROOT):
        parser.error(f"--out must be outside the repository ({_REPO_ROOT})")
    return args


def _teams_path(games_path: str) -> str:
    parent, last = games_path.rsplit("/", 1)
    if last != "games":
        raise ValueError(f"games path {games_path!r} does not end in /games")
    return f"{parent}/teams"


def _yes_no(games: list[Any], key: str) -> str:
    return "yes" if any(isinstance(g, dict) and key in g for g in games) else "no"


def _get(
    source: BalldontlieSource, label: str, path: str, query: list[tuple[str, str]]
) -> dict[str, Any] | None:
    """One GET, printing its path and status; None when it failed."""
    print(f"{label}path: {path}")
    try:
        status, body = source.get(path, query)
    except SourceError as exc:
        print(f"{label}status: {exc.status if exc.status is not None else 'no answer'}")
        print(f"{label}error: {exc}")
        return None
    print(f"{label}status: {status}")
    return body if status == 200 else None


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        source = BalldontlieSource.from_environment()
    except SourceConfigError as exc:
        print(f"probe not run: {exc}", file=sys.stderr)
        return 1

    body = _get(
        source,
        "",
        source.games_path,
        [("dates[]", args.date.isoformat()), ("per_page", "100")],
    )
    if body is None:
        return 1
    games = body["data"]
    first = games[0] if games and isinstance(games[0], dict) else {}
    print(f"games: {len(games)}")
    print(f"keys: {', '.join(sorted(first))}")
    print(f"home_q1: {_yes_no(games, 'home_q1')}")
    print(f"postponed: {_yes_no(games, 'postponed')}")
    print(f"datetime: {first.get('datetime')}")
    if args.out is not None:
        args.out.write_text(json.dumps(body, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"written: {args.out}")

    if args.teams:
        teams = _get(source, "teams ", _teams_path(source.games_path), [("per_page", "100")])
        if teams is None:
            return 1
        for team in teams["data"]:
            print(f"team {team.get('id')} {team.get('abbreviation')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

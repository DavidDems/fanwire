"""Runs a predictions batch step by hand (PREDICTIONS-004).

    python scripts/predictions_run.py settle [--recheck-season YYYY-YY]

`settle` takes the settlement lock, runs app.predictions.settlement.run and
commits, then, with the lock released, publishes one PicksSettled per changed
user through app.dependencies.get_event_bus(). It prints the result as one
JSON object and exits 0. When another settlement holds the lock it prints
"already running" and exits 1, with nothing written; any other failure exits
1 with its message redacted (app.migrate.redact), so no database URL is
printed. An unknown command exits 2 (argparse).

`--recheck-season` re-examines every settled pick and final prediction of
that season, for a corrected result older than the 14-day re-check.
"""

from __future__ import annotations

import sys
from pathlib import Path

# scripts/ has no __init__.py (same as scripts/seed_perf.py): BACKEND_ROOT on
# sys.path makes `app` importable when the script is run by path.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import argparse
import json
from dataclasses import asdict

from app.db import make_engine, make_session_factory
from app.dependencies import get_event_bus, get_settings
from app.migrate import redact
from app.predictions import settlement


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a predictions batch step by hand.")
    commands = parser.add_subparsers(dest="command", required=True)
    settle = commands.add_parser("settle", help="settle picks and predictions, then publish")
    settle.add_argument(
        "--recheck-season",
        metavar="YYYY-YY",
        help="also re-examine every settled pick and final prediction of this season",
    )
    return parser.parse_args(argv)


def _settle(recheck_season: str | None) -> int:
    database_url = get_settings().database_url
    engine = make_engine(database_url)
    try:
        with make_session_factory(engine)() as session, settlement.locked(session):
            result = settlement.run(session, recheck_season=recheck_season)
            session.commit()
        settlement.publish(result, get_event_bus())
    except settlement.SettlementLocked as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 -- reported redacted, exit 1
        message = redact(f"{type(exc).__name__}: {exc}", database_url)
        print(f"settle failed: {message}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    print(json.dumps(asdict(result)))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    return _settle(args.recheck_season)


if __name__ == "__main__":
    sys.exit(main())

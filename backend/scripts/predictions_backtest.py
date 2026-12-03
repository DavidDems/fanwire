"""Prints a model's walk-forward backtest (PREDICTIONS-008).

    python scripts/predictions_backtest.py --model elo-mov-1

Reads every completed game from REPLAY_FROM_SEASON on through
app.events.service.final_games on the settings' DATABASE_URL, runs
app.predictions.backtest.run_backtest and prints format_report, then the
elapsed seconds. Writes nothing: the session is only read, then rolled back
and closed, so the script is safe against any database. An unknown --model
exits 2 listing the known keys (argparse); a failure to read exits 1 with its
message redacted (app.migrate.redact), so no database URL is printed.
"""

from __future__ import annotations

import sys
from pathlib import Path

# scripts/ has no __init__.py (same as scripts/predictions_run.py):
# BACKEND_ROOT on sys.path makes `app` importable when run by path.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import argparse
import time

from app.db import make_engine, make_session_factory
from app.dependencies import get_settings
from app.events.service import final_games
from app.migrate import redact
from app.predictions.backtest import REPLAY_FROM_SEASON, format_report, run_backtest
from app.predictions.forecasting.registry import MODELS


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Print a model's walk-forward backtest.")
    parser.add_argument(
        "--model",
        required=True,
        choices=sorted(MODELS),
        help="the model key to backtest",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    model = MODELS[args.model]()
    database_url = get_settings().database_url
    started = time.perf_counter()
    engine = make_engine(database_url)
    try:
        with make_session_factory(engine)() as session:
            try:
                games = final_games(session, REPLAY_FROM_SEASON)
            finally:
                session.rollback()
    except Exception as exc:  # noqa: BLE001 -- reported redacted, exit 1
        message = redact(f"{type(exc).__name__}: {exc}", database_url)
        print(f"backtest failed: {message}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    report = run_backtest(model, games)
    print(format_report(report))
    print(f"elapsed {time.perf_counter() - started:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Seeds dev forecasts from a fixture model (PREDICTIONS-011, ADR 0049 item 2).

    python scripts/seed_dev_predictions.py [--unfeature]

Registers one featured, `live` prediction model, `dev-fixture`, and upserts an
`open` model_predictions row for every upcoming game with both teams decided
whose tip-off is within the next 7 days, so the predictions UI has a forecast
to show in backend-dev. The probability is a pure function of the game's id
(`fixture_probability`): the same game always gets the same, non-round value,
and some home teams are underdogs.

- `now` is the database's `SELECT now()`, read once: the freeze trigger
  compares with it, and the tests' fixed clock replaces it.
- The games are app.events.service.upcoming_games(now, now + 7 days); each
  row's tipoff_at is app.predictions.service.lock_at(game); a game is forecast
  when now < tipoff_at <= now + 7 days.
- One SELECT of dev-fixture's non-void rows for those games, then batched
  writes: a missing row is inserted, an open row whose stored tip-off has not
  passed and whose values differ is refreshed, an equal row is left alone, and
  a row whose stored tip-off has passed is never written (the trigger refuses
  it) and is counted in `skipped_locked`.
- When another model is featured it wins: nothing is written, exit 1.

A run is one transaction. It prints one JSON object, {"model_key",
"inserted", "refreshed", "unchanged", "skipped_locked"}, on stdout and exits 0.
Rerun it daily: a forecast must exist before tip-off.

`--unfeature` sets dev-fixture's featured false and status `retired` (its rows
stay: model_predictions rows are never deleted), so another model, in practice
PREDICTIONS-009's `elo-mov-1`, can be featured. Run it before that migration
in a dev database (ADR 0049 item 8).

Fail-closed by design: refuses to run unless `ENVIRONMENT` is exactly
`"development"` or `"perf"`, before any database connection, so it can never
write to a deployed database.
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
import hashlib
import json
import os
from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func, insert, select, update
from sqlalchemy.orm import Session

from app.db import make_engine, make_session_factory
from app.dependencies import get_settings
from app.events.service import upcoming_games
from app.migrate import redact
from app.predictions.models import ModelPrediction, ModelVersion
from app.predictions.service import lock_at

ALLOWED_ENVIRONMENTS = ("development", "perf")

MODEL_KEY = "dev-fixture"
MODEL_NAME = "Development fixture (not a real model)"
MODEL_DESCRIPTION = "Fixture forecasts for local testing only. Never deployed."
MODEL_CODE_REF = "scripts/seed_dev_predictions.py"
INPUTS = {"source": MODEL_KEY}
WINDOW = timedelta(days=7)

_HOME_EDGE = Decimal("0.5600")
_FLOOR = Decimal("0.2500")
_CEILING = Decimal("0.7500")
_PROB_PLACES = Decimal("0.0001")
_MARGIN_PLACES = Decimal("0.1")


def fixture_probability(nba_game_id: int) -> Decimal:
    """The home win probability for a game: 0.56 plus a jitter of +-0.19
    hashed from its id, clamped to 0.25..0.75, 4 places (ROUND_HALF_UP)."""
    digest = hashlib.sha256(str(nba_game_id).encode()).digest()
    jitter = Decimal(int.from_bytes(digest[:8], "big") % 3801 - 1900) / Decimal(10000)
    p = min(max(_HOME_EDGE + jitter, _FLOOR), _CEILING)
    return p.quantize(_PROB_PLACES, rounding=ROUND_HALF_UP)


def _expected_margin(home_win_prob: Decimal) -> Decimal:
    return ((home_win_prob - Decimal("0.5")) * 28).quantize(_MARGIN_PLACES, rounding=ROUND_HALF_UP)


class AnotherModelFeatured(Exception):
    """A model other than dev-fixture is featured; it wins."""


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed dev forecasts from the dev-fixture model.")
    parser.add_argument(
        "--unfeature",
        action="store_true",
        help="set dev-fixture's featured false and status retired, and write no forecast",
    )
    return parser.parse_args(argv)


def _feature_model(session: Session) -> int:
    """dev-fixture's id, inserted or set live and featured; raises
    AnotherModelFeatured, before any write, when another model is featured."""
    other = session.scalar(
        select(ModelVersion.key).where(ModelVersion.featured, ModelVersion.key != MODEL_KEY)
    )
    if other is not None:
        raise AnotherModelFeatured(
            f"{other} is already featured; {MODEL_KEY} wrote nothing "
            f"(run with --unfeature only to hand the flag back)"
        )
    model = session.scalars(select(ModelVersion).where(ModelVersion.key == MODEL_KEY)).one_or_none()
    if model is None:
        model = ModelVersion(
            key=MODEL_KEY,
            name=MODEL_NAME,
            description=MODEL_DESCRIPTION,
            params={},
            code_ref=MODEL_CODE_REF,
            status="live",
            featured=True,
        )
        session.add(model)
    else:
        model.status = "live"
        model.featured = True
    session.flush()
    return model.id


def _seed(session: Session) -> dict[str, Any]:
    """The run's summary: the model key and the four counts."""
    now: datetime = session.execute(select(func.now())).scalar_one()
    model_id = _feature_model(session)

    window = [
        (game, tipoff_at)
        for game in upcoming_games(session, now, now + WINDOW)
        if now < (tipoff_at := lock_at(game)) <= now + WINDOW
    ]
    stored = {
        row.nba_game_id: row
        for row in session.execute(
            select(
                ModelPrediction.id,
                ModelPrediction.nba_game_id,
                ModelPrediction.status,
                ModelPrediction.season,
                ModelPrediction.home_team_id,
                ModelPrediction.away_team_id,
                ModelPrediction.tipoff_at,
                ModelPrediction.home_win_prob,
                ModelPrediction.expected_margin,
            ).where(
                ModelPrediction.model_id == model_id,
                ModelPrediction.status != "void",
                ModelPrediction.nba_game_id.in_([game.nba_game_id for game, _ in window]),
            )
        )
    }

    inserts: list[dict[str, Any]] = []
    refreshes: list[dict[str, Any]] = []
    unchanged = skipped_locked = 0
    for game, tipoff_at in window:
        prob = fixture_probability(game.nba_game_id)
        values = {
            "season": game.season,
            "home_team_id": game.home_team_id,
            "away_team_id": game.away_team_id,
            "tipoff_at": tipoff_at,
            "home_win_prob": prob,
            "expected_margin": _expected_margin(prob),
        }
        row = stored.get(game.nba_game_id)
        if row is None:
            inserts.append(
                {
                    **values,
                    "model_id": model_id,
                    "nba_game_id": game.nba_game_id,
                    "expected_total": None,
                    "inputs": INPUTS,
                    "computed_at": now,
                    "status": "open",
                }
            )
        elif row.tipoff_at <= now or row.status != "open":
            skipped_locked += 1
        elif all(getattr(row, name) == value for name, value in values.items()):
            unchanged += 1
        else:
            refreshes.append({**values, "id": row.id, "computed_at": now})

    if inserts:
        session.execute(insert(ModelPrediction), inserts)
    if refreshes:
        session.execute(update(ModelPrediction), refreshes)
    return {
        "model_key": MODEL_KEY,
        "inserted": len(inserts),
        "refreshed": len(refreshes),
        "unchanged": unchanged,
        "skipped_locked": skipped_locked,
    }


def _unfeature(session: Session) -> str:
    model = session.scalars(select(ModelVersion).where(ModelVersion.key == MODEL_KEY)).one_or_none()
    if model is None:
        return f"no {MODEL_KEY} model; nothing to unfeature"
    model.featured = False
    model.status = "retired"
    return f"{MODEL_KEY} unfeatured (status retired)"


def main(argv: Sequence[str] | None = None) -> int:
    environment = os.environ.get("ENVIRONMENT")
    if environment not in ALLOWED_ENVIRONMENTS:
        print(
            f"refusing to run: ENVIRONMENT={environment!r}, but this script only ever "
            f"runs in one of {ALLOWED_ENVIRONMENTS!r} -- it writes fixture forecasts "
            "that must never reach a real database",
            file=sys.stderr,
        )
        return 1
    args = _parse_args(argv)

    database_url = get_settings().database_url
    engine = make_engine(database_url)
    try:
        with make_session_factory(engine)() as session, session.begin():
            if args.unfeature:
                message = _unfeature(session)
            else:
                summary = _seed(session)
    except AnotherModelFeatured as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 -- reported redacted, exit 1
        failure = redact(f"{type(exc).__name__}: {exc}", database_url)
        print(f"seed_dev_predictions failed: {failure}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()

    if args.unfeature:
        print(message)
    else:
        print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())

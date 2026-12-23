"""Fits the Fanwire Rating on the database's full history (RATINGS-002).

    python scripts/ratings_fit.py --data-from-db --downloaded 2026-12-19

Reads every completed game from --from-season on through
app.events.service.rating_games on the settings' DATABASE_URL, fits every
constant (app.ratings.fit), writes app/ratings/constants.py (--out) and prints
the report; --report-out also writes it as the wiki pages 0x0Ab (results) and 0x0Ac (spot-check lists). Writes nothing
to the database: the session is only read, then rolled back and closed. A
failure to read exits 1 with its message redacted (app.migrate.redact).

The fit replays about 30,000 games per candidate constant set, so a full fit
takes tens of minutes. Narrow it with --parameters, --sweeps and --pm-weights
while testing.

To score and write a rule an experiment already chose, without a search, change
the committed constants with --set and fit nothing:

    python scripts/ratings_fit.py --data-from-db --parameters none --pm-weights 0 \\
        --set deviation_scale=3 --set anchor=0.9
"""

from __future__ import annotations

import sys
from pathlib import Path

# scripts/ has no __init__.py: BACKEND_ROOT on sys.path makes `app` importable.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import argparse
import dataclasses
import json
import time
from datetime import date

from app.db import make_engine, make_session_factory
from app.dependencies import get_settings
from app.events.service import player_names, rating_games
from app.migrate import redact
from app.ratings.evaluate import (
    EloMov1Candidate,
    LineupCandidate,
    Windows,
    evaluate,
    report_scores,
    season_range,
)
from app.ratings.fit import DEFAULT_PM_WEIGHTS, fit, render_constants
from app.ratings.params import DEFAULT_PARAMS, STARTING_PARAMS, STAT_NAMES, RatingParams
from app.ratings.replay import replay
from app.ratings.report import player_ids_to_name, render_report, split_spot_check
from app.ratings.team_model import TeamEloCandidate

DEFAULT_OUT = BACKEND_ROOT / "app" / "ratings" / "constants.py"


def _setting(text: str) -> tuple[str, object]:
    """`name=value`: a RatingParams field or `weights.<stat>`, the value as JSON."""
    name, _, value = text.partition("=")
    known = {f.name for f in dataclasses.fields(RatingParams)} - {"weights"}
    if name not in known | {f"weights.{stat}" for stat in STAT_NAMES}:
        raise argparse.ArgumentTypeError(f"{name!r} is not a rating parameter")
    try:
        return name, json.loads(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{name}: {value!r} is not a JSON value") from None


def _start(settings: list[tuple[str, object]]) -> RatingParams:
    """The design's starting values, or with --set the committed constants changed."""
    if not settings:
        return STARTING_PARAMS
    fields = dict(settings)
    weights = dict(DEFAULT_PARAMS.weights)
    for name in [n for n in fields if n.startswith("weights.")]:
        weights[name.removeprefix("weights.")] = fields.pop(name)  # type: ignore[assignment]
    return dataclasses.replace(DEFAULT_PARAMS, weights=weights, **fields)  # type: ignore[arg-type]


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fit the Fanwire Rating.")
    parser.add_argument("--data-from-db", action="store_true", required=True)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="constants.py to write")
    parser.add_argument("--report-out", type=Path, help="also write the report as a wiki page")
    parser.add_argument("--from-season", default="1979-80")
    parser.add_argument("--fit-from", default="1981-82")
    parser.add_argument("--fit-to", default="2004-05")
    parser.add_argument("--validation-from", default="2000-01")
    parser.add_argument("--validation-to", help="default: --fit-to")
    parser.add_argument("--report-from", default="2005-06")
    parser.add_argument("--report-to", default="2025-26")
    parser.add_argument("--sweeps", type=int, default=4)
    parser.add_argument(
        "--pm-weights",
        default=",".join(str(w) for w in DEFAULT_PM_WEIGHTS),
        help="candidate plus-minus weights, comma separated",
    )
    parser.add_argument(
        "--parameters", help="fit only these (comma separated), or none; default all"
    )
    parser.add_argument(
        "--set",
        dest="settings",
        type=_setting,
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="start from the committed constants with this one changed (repeatable)",
    )
    parser.add_argument("--downloaded", default="unknown", help="the dataset's download date")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    windows = Windows(
        fit=season_range(args.fit_from, args.fit_to),
        validation=season_range(args.validation_from, args.validation_to or args.fit_to),
        report=season_range(args.report_from, args.report_to),
    )
    database_url = get_settings().database_url
    started = time.perf_counter()
    engine = None
    try:
        engine = make_engine(database_url)
        with make_session_factory(engine)() as session:
            try:
                games = rating_games(session, args.from_season)
                run_for_names = replay(games)  # to know which players the lists name
                names = player_names(session, player_ids_to_name(run_for_names))
            finally:
                session.rollback()
    except Exception as exc:  # noqa: BLE001 -- reported redacted, exit 1
        print(
            f"fit failed: {redact(f'{type(exc).__name__}: {exc}', database_url)}", file=sys.stderr
        )
        return 1
    finally:
        if engine is not None:
            engine.dispose()

    parameters = args.parameters.split(",") if args.parameters else None
    if args.parameters == "none":
        parameters = []
    pm_weights = tuple(float(w) for w in args.pm_weights.split(","))
    result = fit(
        games,
        windows,
        pm_weights=pm_weights,
        sweeps=args.sweeps,
        parameters=parameters,
        start=_start(args.settings),
    )
    today = date.today().isoformat()
    elo = EloMov1Candidate()
    lineup = evaluate(LineupCandidate(result.params), games, windows, baseline=elo)
    elo_report = evaluate(elo, games, windows)
    args.out.write_text(
        render_constants(
            result,
            windows,
            dataset_downloaded=args.downloaded,
            fitted_on=today,
            report_scores=report_scores(lineup, elo_report),
        ),
        encoding="utf-8",
    )
    variants = {
        "margin rating": TeamEloCandidate(margin=True),
        "back-to-back 30": TeamEloCandidate(back_to_back=True),
        "rolling home edge": TeamEloCandidate(rolling_home=True),
        "all three": TeamEloCandidate(margin=True, back_to_back=True, rolling_home=True),
    }
    team_terms = {
        label: evaluate(candidate, games, windows, baseline=elo)
        for label, candidate in variants.items()
    }
    run = replay(games, result.params)
    report = render_report(
        result=result,
        windows=windows,
        lineup=lineup,
        elo=elo_report,
        team_terms=team_terms,
        run=run,
        names=names,
        dataset_downloaded=args.downloaded,
        fitted_on=today,
    )
    print(report)
    if args.report_out:
        results, spot_check = split_spot_check(report)
        args.report_out.write_text(results, encoding="utf-8")
        (args.report_out.parent / "0x0Ac-ratings-spot-check.md").write_text(
            spot_check, encoding="utf-8"
        )
    print(f"\nelapsed {time.perf_counter() - started:.1f} s ({result.evaluations} replays)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

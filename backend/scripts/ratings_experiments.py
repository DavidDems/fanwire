"""Track 57 rating experiments: fit a rule variant, score it, write one result file.

Exploratory tooling, not part of the app. A config is {"name", "set": {RatingParams
field: value}, "fit": [parameter names to tune], "sweeps", "pm_weight"}. The
tuning window fits 1981-82..2014-15; the report window 2015-16..2024-25 is scored
only after the fit; 2025-26 and 2026-27 are sealed (their lists are printed for a
human, never used to rank a rule). Outside yardstick: PlayerAwards.csv (readout
only). Resumable: a config whose result file exists is skipped.

    python scripts/ratings_experiments.py --configs configs.json --out DIR --awards PlayerAwards.csv --worker 0 --workers 5
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import time
import traceback
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import select

from app.db import make_engine, make_session_factory
from app.dependencies import get_settings
from app.events.models import Player
from app.events.service import RatingGame, player_names, rating_games
from app.ratings import computation as c
from app.ratings.evaluate import EloMov1Candidate, LineupCandidate, Windows, evaluate, season_range
from app.ratings.fit import SPECS, FitData, ParamSpec, coordinate_search, objective
from app.ratings.params import DEFAULT_PARAMS, STAT_NAMES, RatingParams
from app.ratings.replay import replay
from scripts.ratings_yardstick import (
    MINUTE,
    award_percentile,
    decade_shares,
    hit_rate,
    read_awards,
    season_top,
)

FIT_SEASONS = season_range("1981-82", "2014-15")
VALIDATION = season_range("2010-11", "2014-15")
REPORT = season_range("2015-16", "2024-25")
SEALED = frozenset({"2025-26", "2026-27"})
WINDOWS = Windows(fit=FIT_SEASONS, validation=VALIDATION, report=REPORT, sealed=SEALED)
SCORED_SEASONS = season_range("1981-82", "2024-25")
RECENT = season_range("2015-16", "2024-25")
EARLY = season_range("1990-91", "2004-05")
LATE = season_range("2019-20", "2024-25")
MIN_SECONDS = 1000 * MINUTE

# The rule variants' own search ranges (the app's SPECS cover the committed constants).
EXTRA_SPECS = {
    "anchor": ParamSpec("anchor", 1.0, 0.0, 1.0, 0.25),
    "deviation_scale": ParamSpec("deviation_scale", 1.0, 0.5, 4.0, 0.5),
    "reliability_minutes": ParamSpec("reliability_minutes", 0.0, 0.0, 2.0, 0.2),
    "forecast_temperature": ParamSpec("forecast_temperature", 1.0, 0.4, 1.2, 0.1),
}


def apply_values(base: RatingParams, values: dict[str, float]) -> RatingParams:
    weights = dict(base.weights)
    fields: dict[str, object] = {}
    for name, value in values.items():
        if name.startswith("weights."):
            weights[name.removeprefix("weights.")] = float(value)
        elif name == "projection_games":
            fields[name] = round(value)
        else:
            fields[name] = float(value)
    return dataclasses.replace(base, weights=weights, **fields)  # type: ignore[arg-type]


def current_value(params: RatingParams, name: str) -> float:
    if name.startswith("weights."):
        return float(params.weights.get(name.removeprefix("weights."), 0.0))
    return float(getattr(params, name))


def spec_for(name: str, params: RatingParams) -> ParamSpec:
    spec = EXTRA_SPECS.get(name) or SPECS[name]
    return dataclasses.replace(spec, start=current_value(params, name))


def tune(
    games,
    base: RatingParams,
    names: list[str],
    sweeps: int,
    pm_weight: float,
    fit_seasons=FIT_SEASONS,
):
    """Coordinate search of `names` on the tuning seasons' log loss, from `base`."""
    if not names:
        return base, 0
    data = FitData(games, fit_seasons, ())
    specs = [spec_for(n, base) for n in names]
    count = [0]

    def total(values: dict[str, float]) -> float:
        count[0] += 1
        return objective(apply_values(base, values), data, pm_weight, 0.0).total

    values, _ = coordinate_search(total, specs, sweeps)
    return apply_values(base, values), count[0]


def season_table(run) -> dict[str, dict[int, tuple[float, float, int]]]:
    """{season: {player: (end rating, peak, seconds)}}."""
    table: dict[str, dict[int, tuple[float, float, int]]] = {}
    for (pid, season), sr in run.seasons.items():
        table.setdefault(season, {})[pid] = (sr.end, sr.peak, sr.seconds)
    return table


def season_spreads(table) -> dict[str, float]:
    out = {}
    for season, rows in table.items():
        ratings = {p: v[0] for p, v in rows.items()}
        seconds = {p: v[2] for p, v in rows.items()}
        out[season] = c.weighted_spread(ratings, seconds)
    return out


def decade_of(season: str) -> str:
    return f"{season[:3]}0s"


def mean(values) -> float | None:
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def yardsticks(run, awards, person_to_db):
    table = season_table(run)
    spreads = season_spreads(table)
    named = {
        key: {person_to_db[p] for p in people if p in person_to_db}
        for key, people in awards.items()
    }
    per_season: dict[str, dict[str, float | None]] = {}
    for season in SCORED_SEASONS:
        rows = table.get(season, {})
        ranking = season_top({p: (v[0], v[2]) for p, v in rows.items()}, min_seconds=MIN_SECONDS)
        star = named.get((season, "All-Star"), set())
        nba = named.get((season, "All-NBA"), set())
        mvp = named.get((season, "MVP"), set())
        per_season[season] = {
            "allstar20": hit_rate(ranking, star, n=20) if star else None,
            "allnba": award_percentile(ranking, nba) if nba else None,
            "mvp": award_percentile(ranking, mvp) if mvp else None,
            "mvp_top5": (1.0 if any(p in mvp for p in ranking[:5]) else 0.0) if mvp else None,
        }

    def pooled(key: str, seasons) -> float | None:
        return mean(per_season[s][key] for s in seasons if s in per_season)

    out: dict[str, object] = {}
    for label, seasons in (("all", SCORED_SEASONS), ("recent", RECENT)):
        for key in ("allstar20", "allnba", "mvp", "mvp_top5"):
            out[f"{key}_{label}"] = pooled(key, seasons)
    out["spread_early"] = mean(spreads.get(s) for s in EARLY)
    out["spread_late"] = mean(spreads.get(s) for s in LATE)
    out["spread_ratio"] = (
        out["spread_late"] / out["spread_early"]
        if out["spread_early"] and out["spread_late"]
        else None
    )
    # All-time: each player's best season, raw and era-normalised (peak above 1500 in that season's spreads).
    best_raw: dict[int, tuple[float, str]] = {}
    best_z: dict[int, tuple[float, str]] = {}
    for season in SCORED_SEASONS:
        spread = spreads.get(season)
        for pid, (_, peak, seconds) in table.get(season, {}).items():
            if seconds < MIN_SECONDS or not spread:
                continue
            if pid not in best_raw or peak > best_raw[pid][0]:
                best_raw[pid] = (peak, season)
            z = (peak - c.MEAN_RATING) / spread
            if pid not in best_z or z > best_z[pid][0]:
                best_z[pid] = (z, season)
    careers: dict[int, dict[str, int]] = {}
    for (season, award), ids in named.items():
        for pid in ids:
            careers.setdefault(pid, {}).setdefault(award, 0)
            careers[pid][award] += 1
    seasonal_z: dict[int, list[tuple[float, str]]] = {}
    for season in SCORED_SEASONS:
        spread = spreads.get(season)
        for pid, (_, peak, seconds) in table.get(season, {}).items():
            if seconds >= MIN_SECONDS and spread:
                seasonal_z.setdefault(pid, []).append(((peak - c.MEAN_RATING) / spread, season))
    best_career: dict[int, tuple[float, str]] = {}
    for pid, rows in seasonal_z.items():
        if len(rows) >= 3:
            top5 = sorted(rows, reverse=True)[:5]
            best_career[pid] = (sum(z for z, _ in top5) / len(top5), top5[0][1])
    lists = {}
    for label, best in (("raw", best_raw), ("z", best_z), ("career5", best_career)):
        top = sorted(best, key=lambda p: -best[p][0])
        top100, top50 = top[:100], top[:50]
        shares = decade_shares(
            {
                d: sum(1 for p in top100 if decade_of(best[p][1]) == d)
                for d in {decade_of(best[p][1]) for p in top100}
            }
        )
        out[f"alltime_{label}_max_decade_share"] = max(shares.values()) if shares else None
        out[f"alltime_{label}_decades"] = shares
        out[f"alltime_{label}_allstar6_top50"] = mean(
            1.0 if careers.get(p, {}).get("All-Star", 0) >= 6 else 0.0 for p in top50
        )
        out[f"alltime_{label}_allnba_mean_top50"] = mean(
            careers.get(p, {}).get("All-NBA", 0) for p in top50
        )
        lists[label] = [(p, best[p][0], best[p][1]) for p in top[:40]]
    return out, lists, table, spreads


def run_config(config, games, awards, person_to_db, names_for, elo_cache, out_dir: Path) -> None:
    name = config["name"]
    target = out_dir / f"{name}.json"
    if target.exists():
        return
    started = time.perf_counter()
    base = dataclasses.replace(DEFAULT_PARAMS, **config.get("set", {}))
    fit_seasons = season_range("1981-82", config.get("fit_to", "2014-15"))
    report_seasons = season_range(config.get("report_from", "2015-16"), "2024-25")
    windows = Windows(fit=fit_seasons, validation=VALIDATION, report=report_seasons, sealed=SEALED)
    tuned, evaluations = tune(
        games,
        base,
        config.get("fit", []),
        config.get("sweeps", 3),
        config.get("pm_weight", 0.0),
        fit_seasons,
    )
    fit_seconds = time.perf_counter() - started
    elo = elo_cache
    lineup = evaluate(LineupCandidate(tuned), games, windows, baseline=elo)
    report = lineup.windows["report"]
    cmp = lineup.comparison
    bins = [b for b in report.calibration if b.n]
    overconf = sum(b.n * (b.mean_forecast - b.observed) for b in bins) / sum(b.n for b in bins)
    top_bins = [b for b in bins if b.low >= 0.75]
    overconf_top = (
        sum(b.n * (b.mean_forecast - b.observed) for b in top_bins) / sum(b.n for b in top_bins)
        if top_bins
        else None
    )
    run = replay(games, tuned)
    yard, lists, table, spreads = yardsticks(run, awards, person_to_db)
    ids = {p for label in lists.values() for p, _, _ in label}
    last_season = "2025-26"
    final_rows = sorted(table.get(last_season, {}).items(), key=lambda kv: -kv[1][0])
    final_top = [(p, v[0]) for p, v in final_rows if v[2] >= MIN_SECONDS][:20]
    ids |= {p for p, _ in final_top}
    names = names_for(ids)
    changed = {
        k: v
        for k, v in {
            **{f"weights.{n}": tuned.weights.get(n) for n in STAT_NAMES},
            **{
                f.name: getattr(tuned, f.name)
                for f in dataclasses.fields(tuned)
                if f.name != "weights"
            },
        }.items()
        if v
        != (
            DEFAULT_PARAMS.weights.get(k.removeprefix("weights."))
            if k.startswith("weights.")
            else getattr(DEFAULT_PARAMS, k)
        )
    }
    by_season = {}
    for season, m in lineup.by_season.items():
        if season in report_seasons:
            season_bins = [b for b in m.calibration if b.n]
            by_season[season] = {
                "brier": m.brier,
                "overconfidence": sum(b.n * (b.mean_forecast - b.observed) for b in season_bins)
                / sum(b.n for b in season_bins),
            }
    sealed_result = None
    if config.get("open_sealed"):
        sealed_windows = Windows(
            fit=fit_seasons,
            validation=VALIDATION,
            report=tuple(sorted(SEALED)),
            sealed=SEALED,
        )
        sealed_eval = evaluate(
            LineupCandidate(tuned), games, sealed_windows, baseline=elo, open_sealed=True
        )
        sc = sealed_eval.comparison
        sealed_result = {
            "opened": sorted(SEALED),
            "games": sealed_eval.windows["report"].n,
            "brier": sealed_eval.windows["report"].brier,
            "delta_brier_vs_elo_mov_1": None if sc is None else sc.delta_brier,
            "ci": None if sc is None else [sc.ci_low, sc.ci_high],
            "seasons_better": None if sc is None else [sc.seasons_better, sc.seasons],
        }
    result = {
        "name": name,
        "by_season": by_season,
        "sealed": sealed_result,
        "config": config,
        "changed_from_committed": changed,
        "fit_evaluations": evaluations,
        "fit_seconds": round(fit_seconds, 1),
        "total_seconds": round(time.perf_counter() - started, 1),
        "report_games": report.n,
        "brier": report.brier,
        "log_loss": report.log_loss,
        "accuracy": report.accuracy,
        "delta_brier_vs_elo_mov_1": None if cmp is None else cmp.delta_brier,
        "ci": None if cmp is None else [cmp.ci_low, cmp.ci_high],
        "seasons_better": None if cmp is None else [cmp.seasons_better, cmp.seasons],
        "overconfidence": overconf,
        "overconfidence_top": overconf_top,
        "ranked": bool(cmp is not None and cmp.delta_brier < 0 and cmp.ci_high < 0),
        "yardstick": yard,
        "spreads": {s: round(v, 1) for s, v in spreads.items()},
        "alltime_lists": {
            label: [[names.get(p, str(p)), round(v, 3), s] for p, v, s in rows]
            for label, rows in lists.items()
        },
        "final_season_top20_unscored": [[names.get(p, str(p)), round(r, 0)] for p, r in final_top],
    }
    target.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(
        f"{name}: done in {result['total_seconds']}s ranked={result['ranked']} brier_delta={result['delta_brier_vs_elo_mov_1']}",
        flush=True,
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--configs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--awards", type=Path, required=True)
    parser.add_argument("--worker", type=int, default=0)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    configs = json.loads(args.configs.read_text(encoding="utf-8"))[args.worker :: args.workers]
    engine = make_engine(get_settings().database_url)
    with make_session_factory(engine)() as session:
        games: list[RatingGame] = rating_games(session, "1979-80")
        person_to_db = {p: i for i, p in session.execute(select(Player.id, Player.nba_person_id))}
        session.rollback()
    awards = read_awards(args.awards)

    def names_for(ids):
        with make_session_factory(engine)() as session:
            out = player_names(session, ids)
            session.rollback()
        return out

    elo = EloMov1Candidate()
    for config in configs:
        try:
            run_config(config, games, awards, person_to_db, names_for, elo, args.out)
        except Exception:  # noqa: BLE001 -- recorded, the next config still runs
            (args.out / f"{config['name']}.error.txt").write_text(
                traceback.format_exc(), encoding="utf-8"
            )
            print(f"{config['name']}: FAILED (see .error.txt)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

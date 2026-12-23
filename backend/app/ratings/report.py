"""The fit's written report (`0x0Ab-ratings-fit-results.md`) and its checks.

Everything here is a pure function of a `RatingRun` and the evaluations, so
the script that prints it is thin and the sections are testable.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.ratings.evaluate import EvaluationReport, Windows
from app.ratings.fit import FitResult
from app.ratings.params import STAT_NAMES
from app.ratings.run import FIRST_RANKED_SEASON, RatingRun

# A player counts for a season's lists once he has played this many seconds
# in it (about 200 minutes): below that his rating is mostly his start value.
MIN_SEASON_SECONDS = 12_000
TOP_PEAKS = 50
TOP_PER_SPOT_SEASON = 20
SPOT_SEASONS = ("1985-86", "1995-96", "2005-06", "2015-16", "2025-26")
TOP_ALL_TIME = 100


@dataclass(frozen=True)
class PlayerSeason:
    player_id: int
    season: str
    end: float
    peak: float
    seconds: int


def player_seasons(run: RatingRun) -> list[PlayerSeason]:
    seconds: dict[tuple[int, str], int] = defaultdict(int)
    for player_id, points in run.players.items():
        for point in points:
            seconds[(player_id, point.season)] += point.seconds
    return [
        PlayerSeason(player_id, season, rating.end, rating.peak, seconds[(player_id, season)])
        for (player_id, season), rating in run.seasons.items()
    ]


def season_spreads(rows: Sequence[PlayerSeason]) -> dict[str, float]:
    """The seconds-weighted standard deviation of end-of-season ratings."""
    by_season: dict[str, list[PlayerSeason]] = defaultdict(list)
    for row in rows:
        by_season[row.season].append(row)
    spreads = {}
    for season, group in by_season.items():
        total = sum(r.seconds for r in group)
        mean = sum(r.end * r.seconds for r in group) / total
        spreads[season] = math.sqrt(sum(r.seconds * (r.end - mean) ** 2 for r in group) / total)
    return dict(sorted(spreads.items()))


def peak_decades(rows: Sequence[PlayerSeason]) -> dict[str, int]:
    """Of the all-time top 100 peak ratings (each player once, from
    `FIRST_RANKED_SEASON`), how many were reached in each decade."""
    best: dict[int, PlayerSeason] = {}
    for row in rows:
        if row.season < FIRST_RANKED_SEASON or row.seconds < MIN_SEASON_SECONDS:
            continue
        if row.player_id not in best or row.peak > best[row.player_id].peak:
            best[row.player_id] = row
    top = sorted(best.values(), key=lambda r: (-r.peak, r.player_id))[:TOP_ALL_TIME]
    counts: dict[str, int] = defaultdict(int)
    for row in top:
        counts[f"{int(row.season[:4]) // 10 * 10}s"] += 1
    return dict(sorted(counts.items()))


def _fmt(value: float | None, places: int = 4) -> str:
    return "n/a" if value is None else f"{value:.{places}f}"


def _metrics_row(label: str, report: EvaluationReport, window: str = "report") -> str:
    m = report.windows[window]
    cmp = report.comparison
    if cmp is None:
        return (
            f"| {label} | {m.n} | {_fmt(m.brier)} | {_fmt(m.log_loss)} | {_fmt(m.accuracy)} | | | |"
        )
    return (
        f"| {label} | {m.n} | {_fmt(m.brier)} | {_fmt(m.log_loss)} | {_fmt(m.accuracy)} | "
        f"{cmp.delta_brier:+.5f} | {cmp.ci_low:+.5f} to {cmp.ci_high:+.5f} | "
        f"{cmp.seasons_better} of {cmp.seasons} |"
    )


_TABLE_HEAD = (
    "| Model | Games | Brier | Log loss | Accuracy | Δ Brier vs elo-mov-1 | 95 % interval | Seasons better |\n"
    "|---|---|---|---|---|---|---|---|"
)


def _calibration(report: EvaluationReport) -> str:
    rows = ["| Favourite's p | Games | Forecast | Observed |", "|---|---|---|---|"]
    for b in report.windows["report"].calibration:
        if b.n:
            rows.append(
                f"| {b.low:.2f}–{b.high:.2f} | {b.n} | {_fmt(b.mean_forecast, 3)} | {_fmt(b.observed, 3)} |"
            )
    return "\n".join(rows)


def era_check_lines(spreads: Mapping[str, float]) -> list[str]:
    """The era check: the seconds-weighted spread of end-of-season ratings.

    It should not jump at 1996-97 (plus-minus starts) or at a rule change. A row
    for every season overran the reference-doc budget, so this shows the range,
    the step across 1996-97 and every fifth season.
    """
    if not spreads:
        return ["No seasons were rated."]
    seasons = list(spreads)
    low = min(seasons, key=spreads.__getitem__)
    high = max(seasons, key=spreads.__getitem__)
    lines = [
        (
            "The seconds-weighted spread of end-of-season ratings, in Elo, should not jump "
            f"where plus-minus starts or at a rule change. Smallest {spreads[low]:.1f} "
            f"({low}), largest {spreads[high]:.1f} ({high})."
        ),
    ]
    if "1995-96" in spreads and "1996-97" in spreads:
        step = spreads["1996-97"] - spreads["1995-96"]
        lines.append(
            f"Plus-minus starts in 1996-97: 1995-96 {spreads['1995-96']:.1f}, "
            f"1996-97 {spreads['1996-97']:.1f} ({step:+.1f})."
        )
    shown = {seasons[0], seasons[-1], *seasons[::5]}
    lines += ["", "| Season | Spread (Elo) |", "|---|---|"]
    lines += [f"| {s} | {spreads[s]:.1f} |" for s in seasons if s in shown]
    return lines


SPOT_CHECK_HEADING = "## Spot-check list"


def split_spot_check(report: str) -> tuple[str, str]:
    """Split a rendered report into the fit results and the spot-check doc.

    The spot-check lists (top peaks, season lists, annual top threes) are about
    2,000 words on their own, so with the results they overrun one reference
    doc's 2,500-word budget. Each half is a doc of its own; the results link to
    the spot-check doc and back.
    """
    head, marker, tail = report.partition(SPOT_CHECK_HEADING)
    if not marker:
        return report, ""
    results = (
        f"{head.rstrip()}\n\nThe human's spot-check lists are in [[0x0Ac-ratings-spot-check]].\n"
    )
    spot = (
        "---\ntype: reference\n---\n\n"
        "# 0x0Ac — Ratings: spot-check lists\n\n"
        "**Agent-facing.** The lists a human reads before the fit is approved, from the fit in "
        "[[0x0Ab-ratings-fit-results]].\n\n"
        f"{SPOT_CHECK_HEADING}{tail}"
    )
    return results, spot


def render_report(
    *,
    result: FitResult,
    windows: Windows,
    lineup: EvaluationReport,
    elo: EvaluationReport,
    team_terms: Mapping[str, EvaluationReport],
    run: RatingRun,
    names: Mapping[int, str],
    dataset_downloaded: str,
    fitted_on: str,
) -> str:
    params = result.params
    rows = player_seasons(run)
    out = [
        "---\ntype: reference\n---\n",
        "# 0x0Ab — Ratings: fit results\n",
        (
            f"**Agent-facing.** The v1 fit of the Fanwire Rating ([[0x0A-ratings]]), made on {fitted_on} from the dataset downloaded {dataset_downloaded}. "
            'Rerun it with `scripts/ratings_fit.py` (see 0x0A "How to rerun the fit"). A human has not approved it until the PR says so.\n'
        ),
        "## Fitted constants\n",
        (
            f"Fit window {windows.fit[0]}…{windows.fit[-1]}; validation {windows.validation[0]}…{windows.validation[-1]}; "
            f"reported on {windows.report[0]}…{windows.report[-1]}. Plus-minus weight {result.pm_weight} "
            f"(chosen on validation log loss: {', '.join(f'{w}: {v:.5f}' for w, v in result.validation_log_loss.items()) or 'one weight offered'}). "
            f"Objective on the fit seasons: log loss {result.objective.log_loss:.5f}, plus-minus error "
            f"{_fmt(result.objective.pm_error)}, ridge {result.objective.ridge:.5f}.\n"
        ),
        "| Constant | Value |\n|---|---|",
        *(f"| weight {n} | {params.weights.get(n, 0.0):.4f} |" for n in STAT_NAMES),
        f"| K | {params.k:.4f} |",
        f"| home edge H | {params.home_edge:.2f} |",
        f"| R0 | {params.r0:.2f} |",
        f"| carryover | {params.carryover:.4f} |",
        f"| uncertainty b | {params.uncertainty_b:.4f} |",
        f"| uncertainty h | {params.uncertainty_h:.1f} |",
        f"| provisional seconds | {params.provisional_seconds} (not fitted: it does not change a forecast) |",
        f"| margin cap | {params.margin_cap} |",
        f"| spread rescale | {params.spread_rescale} |",
        f"| projection games N | {params.projection_games} |",
        f"| anchor | {params.anchor:g} |",
        f"| deviation scale | {params.deviation_scale:g} |",
        f"| reliability minutes | {params.reliability_minutes:g} |",
        f"| forecast temperature | {params.forecast_temperature:g} |",
        "",
        "## Lineup forecast against elo-mov-1\n",
        (
            "`elo-mov-1` here is replayed over the same games from 1979-80 (research Finding 3: the start changes its Brier by under 0.00001), "
            "so this is a like-for-like comparison, not production's stored record.\n"
        ),
        _TABLE_HEAD,
        _metrics_row("Fanwire Rating lineup", lineup),
        _metrics_row("elo-mov-1", elo),
        "",
        "Calibration of the lineup forecast on the report window:\n",
        _calibration(lineup),
        "",
        "## Team-model terms\n",
        "Each variant of the team Elo on the same games, against `elo-mov-1`, for `PREDICTIONS-013`:\n",
        _TABLE_HEAD,
        *(_metrics_row(label, report) for label, report in team_terms.items()),
        "",
        "## Era check\n",
        *era_check_lines(season_spreads(rows)),
        "",
        f"Decade of each player's best season among the all-time top {TOP_ALL_TIME} peaks (from {FIRST_RANKED_SEASON}):\n",
        "| Decade | Players |\n|---|---|",
        *(f"| {d} | {n} |" for d, n in peak_decades(rows).items()),
        "",
        "## Spot-check list\n",
        f"For the human's approval before anything is stored or shown. A season's lists count players with at least {MIN_SEASON_SECONDS // 60} minutes in it.\n",
        f"### Top {TOP_PEAKS} by all-time peak\n",
        *_peak_list(rows, names),
        "",
        *(
            line
            for season in SPOT_SEASONS
            for line in _season_list(rows, names, season, TOP_PER_SPOT_SEASON)
        ),
        "### Each season's top 3\n",
        "| Season | 1 | 2 | 3 |\n|---|---|---|---|",
        *_top3_rows(rows, names),
        "",
    ]
    return "\n".join(out)


def _name(names: Mapping[int, str], player_id: int) -> str:
    return names.get(player_id, f"player {player_id}")


def _peak_list(rows: Sequence[PlayerSeason], names: Mapping[int, str]) -> list[str]:
    best: dict[int, PlayerSeason] = {}
    for row in rows:
        if row.season < FIRST_RANKED_SEASON or row.seconds < MIN_SEASON_SECONDS:
            continue
        if row.player_id not in best or row.peak > best[row.player_id].peak:
            best[row.player_id] = row
    top = sorted(best.values(), key=lambda r: (-r.peak, r.player_id))[:TOP_PEAKS]
    return ["| # | Player | Peak | Season |", "|---|---|---|---|"] + [
        f"| {i} | {_name(names, r.player_id)} | {r.peak:.0f} | {r.season} |"
        for i, r in enumerate(top, 1)
    ]


def _season_list(
    rows: Sequence[PlayerSeason], names: Mapping[int, str], season: str, count: int
) -> list[str]:
    group = sorted(
        (r for r in rows if r.season == season and r.seconds >= MIN_SEASON_SECONDS),
        key=lambda r: (-r.end, r.player_id),
    )[:count]
    if not group:
        return []
    return [
        f"### Top {count} of {season}\n",
        "| # | Player | End rating |",
        "|---|---|---|",
        *(f"| {i} | {_name(names, r.player_id)} | {r.end:.0f} |" for i, r in enumerate(group, 1)),
        "",
    ]


def _top3_rows(rows: Sequence[PlayerSeason], names: Mapping[int, str]) -> list[str]:
    by_season: dict[str, list[PlayerSeason]] = defaultdict(list)
    for row in rows:
        if row.seconds >= MIN_SEASON_SECONDS:
            by_season[row.season].append(row)
    lines = []
    for season in sorted(by_season):
        top = sorted(by_season[season], key=lambda r: (-r.end, r.player_id))[:3]
        cells = [f"{_name(names, r.player_id)} ({r.end:.0f})" for r in top]
        lines.append(f"| {season} | " + " | ".join(cells + [""] * (3 - len(cells))) + " |")
    return lines


def player_ids_to_name(run: RatingRun) -> set[int]:
    """Every player a list could name: the ids the script looks up."""
    rows = player_seasons(run)
    wanted = {r.player_id for r in rows if r.seconds >= MIN_SEASON_SECONDS}
    return wanted

"""Deliverable 0 of track 41 (PREDICTIONS-007, ADR 0040 item 8): does
`elo-mov-1`'s margin formula reproduce 538's own NBA Elo ratings?

Usage, from `backend/`:
    python scripts/elo_538_check.py PATH [--from-year 2004] [--to-year 2015]

PATH is a local copy of 538's `nbaallelo.csv` (github.com/fivethirtyeight/data,
`nba-elo/`), kept outside the repo. Each game is checked once, from its
`_iscopy` 0 row with `year_id` (the year the season ended) in range: the
row's `elo_n` is recomputed from its own `elo_i`/`opp_elo_i`, the score and
`game_location` with `elo.home_rating_change`, and its `forecast` with
`elo.win_probability`; no sequential replay, so the start rule plays no part.
The carryover check compares each franchise's first game of a season with
`elo.season_carryover` of its previous `elo_n`.

It prints the file's sha256, the rows checked, the elo_n and forecast match
rates and largest differences, the carryover check and up to 20 mismatching
rows.

Exit codes: 0 when at least 99.0 % of rows match elo_n within 0.1; 1 below
that (or no row checked); 2 the file is unreadable or lacks a column (every
missing column is named).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from app.predictions.forecasting import elo

REQUIRED_COLUMNS = (
    "gameorder",
    "_iscopy",
    "year_id",
    "team_id",
    "fran_id",
    "pts",
    "opp_pts",
    "elo_i",
    "elo_n",
    "opp_elo_i",
    "game_location",
    "forecast",
)
ELO_TOLERANCE = 0.1
FORECAST_TOLERANCE = 0.001
CARRYOVER_TOLERANCE = 0.1
PASS_RATE = 99.0
MAX_MISMATCHES_SHOWN = 20

EXIT_PASS = 0
EXIT_FAIL = 1
EXIT_INPUT = 2


@dataclass(frozen=True)
class Row:
    gameorder: int
    iscopy: bool
    year_id: int
    team_id: str
    fran_id: str
    pts: int
    opp_pts: int
    elo_i: float
    elo_n: float
    opp_elo_i: float
    location: str
    forecast: float


@dataclass(frozen=True)
class Checked:
    row: Row
    elo_n: float | None  # None when the row could not be computed
    forecast: float | None
    error: str | None = None

    @property
    def elo_diff(self) -> float | None:
        return None if self.elo_n is None else abs(self.elo_n - self.row.elo_n)

    @property
    def forecast_diff(self) -> float | None:
        return None if self.forecast is None else abs(self.forecast - self.row.forecast)


def team_elo_n(row: Row) -> float:
    """The row's team's rating after the game, from elo.py. H: the team is
    home; A: the opponent is home; N: the team as home with no advantage."""
    if row.location == "H":
        return row.elo_i + elo.home_rating_change(
            row.elo_i, row.opp_elo_i, row.pts, row.opp_pts, elo.HOME_ADVANTAGE
        )
    if row.location == "A":
        return row.elo_i - elo.home_rating_change(
            row.opp_elo_i, row.elo_i, row.opp_pts, row.pts, elo.HOME_ADVANTAGE
        )
    if row.location == "N":
        return row.elo_i + elo.home_rating_change(row.elo_i, row.opp_elo_i, row.pts, row.opp_pts, 0)
    raise ValueError(f"unknown game_location {row.location!r}")


def team_forecast(row: Row) -> float:
    """The row's team's win probability, from elo.py."""
    if row.location == "H":
        return elo.win_probability(row.elo_i, row.opp_elo_i, elo.HOME_ADVANTAGE)
    if row.location == "A":
        return 1 - elo.win_probability(row.opp_elo_i, row.elo_i, elo.HOME_ADVANTAGE)
    if row.location == "N":
        return elo.win_probability(row.elo_i, row.opp_elo_i, 0)
    raise ValueError(f"unknown game_location {row.location!r}")


def check(row: Row) -> Checked:
    try:
        return Checked(row, team_elo_n(row), team_forecast(row))
    except ValueError as exc:
        return Checked(row, None, None, str(exc))


def parse(record: dict[str, str]) -> Row:
    return Row(
        gameorder=int(record["gameorder"]),
        iscopy=record["_iscopy"].strip() == "1",
        year_id=int(record["year_id"]),
        team_id=record["team_id"],
        fran_id=record["fran_id"],
        pts=int(record["pts"]),
        opp_pts=int(record["opp_pts"]),
        elo_i=float(record["elo_i"]),
        elo_n=float(record["elo_n"]),
        opp_elo_i=float(record["opp_elo_i"]),
        location=record["game_location"].strip(),
        forecast=float(record["forecast"]),
    )


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_rows(path: Path) -> tuple[list[Row], list[str]]:
    """The rows, or the missing columns (and no rows)."""
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames or []
        missing = [c for c in REQUIRED_COLUMNS if c not in header]
        if missing:
            return [], missing
        return [parse(record) for record in reader], []


def rate(matched: int, total: int) -> str:
    pct = 100.0 * matched / total if total else 0.0
    return f"{matched} of {total} ({pct:.1f}%)"


def carryover_check(rows: Sequence[Row], from_year: int, to_year: int) -> tuple[int, int, float]:
    """Each franchise's first game of a season in range against
    elo.season_carryover of its previous game's elo_n: (matched, checked,
    largest difference). Every row up to to_year feeds the history, since a
    game is one row per team and the first season in range carries over
    from the one before it."""
    previous: dict[str, Row] = {}
    matched = checked = 0
    largest = 0.0
    for row in sorted(rows, key=lambda r: r.gameorder):
        if row.year_id > to_year:
            continue
        last = previous.get(row.fran_id)
        if last is not None and last.year_id != row.year_id and row.year_id >= from_year:
            diff = abs(row.elo_i - elo.season_carryover(last.elo_n))
            checked += 1
            matched += diff <= CARRYOVER_TOLERANCE
            largest = max(largest, diff)
        previous[row.fran_id] = row
    return matched, checked, largest


def describe(item: Checked) -> str:
    row = item.row
    head = (
        f"gameorder {row.gameorder} {row.year_id} {row.team_id} ({row.location}) "
        f"{row.pts}-{row.opp_pts} elo_i {row.elo_i} opp_elo_i {row.opp_elo_i}"
    )
    if item.error is not None:
        return f"{head}: {item.error}"
    return (
        f"{head}: elo_n {row.elo_n} computed {item.elo_n:.4f} (diff {item.elo_diff:.4f}), "
        f"forecast {row.forecast} computed {item.forecast:.6f}"
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0] if __doc__ else None)
    parser.add_argument("path", type=Path, help="a local copy of 538's nbaallelo.csv")
    parser.add_argument("--from-year", type=int, default=2004, help="first year_id (default 2004)")
    parser.add_argument("--to-year", type=int, default=2015, help="last year_id (default 2015)")
    args = parser.parse_args(argv)
    path: Path = args.path

    try:
        rows, missing = read_rows(path)
        digest = sha256_of(path)
    except (OSError, ValueError, KeyError) as exc:
        print(f"cannot read {path}: {exc}", file=sys.stderr)
        return EXIT_INPUT
    if missing:
        print(f"missing columns: {', '.join(missing)}", file=sys.stderr)
        return EXIT_INPUT

    counted = [
        check(row)
        for row in sorted(rows, key=lambda r: r.gameorder)
        if not row.iscopy and args.from_year <= row.year_id <= args.to_year
    ]
    elo_matched = [c for c in counted if c.elo_diff is not None and c.elo_diff <= ELO_TOLERANCE]
    forecast_matched = [
        c for c in counted if c.forecast_diff is not None and c.forecast_diff <= FORECAST_TOLERANCE
    ]
    elo_largest = max((c.elo_diff for c in counted if c.elo_diff is not None), default=0.0)
    forecast_largest = max(
        (c.forecast_diff for c in counted if c.forecast_diff is not None), default=0.0
    )
    carry_matched, carry_checked, carry_largest = carryover_check(
        rows, args.from_year, args.to_year
    )
    mismatches = [
        c
        for c in counted
        if c.elo_diff is None
        or c.elo_diff > ELO_TOLERANCE
        or c.forecast_diff is None
        or c.forecast_diff > FORECAST_TOLERANCE
    ]

    print(f"file: {path}")
    print(f"sha256: {digest}")
    print(f"years: {args.from_year}-{args.to_year}")
    print(f"mov formula: {elo.MOV_FORMULA}")
    print(f"rows checked: {len(counted)}")
    print(f"elo_n matched within {ELO_TOLERANCE}: {rate(len(elo_matched), len(counted))}")
    print(f"elo_n largest difference: {elo_largest:.4f}")
    print(
        f"forecast matched within {FORECAST_TOLERANCE}: {rate(len(forecast_matched), len(counted))}"
    )
    print(f"forecast largest difference: {forecast_largest:.6f}")
    print(
        f"carryover matched within {CARRYOVER_TOLERANCE}: {rate(carry_matched, carry_checked)}"
        f", largest difference {carry_largest:.4f}"
    )
    print(f"mismatching rows: {len(mismatches)} (showing up to {MAX_MISMATCHES_SHOWN})")
    for item in mismatches[:MAX_MISMATCHES_SHOWN]:
        print(f"  {describe(item)}")

    passed = bool(counted) and 100.0 * len(elo_matched) / len(counted) >= PASS_RATE
    print(f"result: {'pass' if passed else 'fail'} (pass mark {PASS_RATE}% of elo_n)")
    return EXIT_PASS if passed else EXIT_FAIL


if __name__ == "__main__":
    raise SystemExit(main())

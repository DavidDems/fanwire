"""An outside yardstick for the rating experiments (track 57): do each season's
top-rated players match the players the league's awards named?

The awards (PlayerAwards.csv in the Kaggle dataset) are a readout only: no
constant is ever fitted to them. Pure functions over {player: (end rating,
seconds)} and sets of award winners, plus a reader for the awards file.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path

MINUTE = 60


def season_top(rows: Mapping[int, tuple[float, int]], *, min_seconds: int) -> list[int]:
    """Players with at least `min_seconds`, best end rating first."""
    qualified = [(rating, pid) for pid, (rating, seconds) in rows.items() if seconds >= min_seconds]
    return [pid for _, pid in sorted(qualified, key=lambda t: (-t[0], t[1]))]


def hit_rate(ranking: Sequence[int], named: set[int], *, n: int) -> float:
    """The share of the top `n` (or fewer, if the ranking is shorter) that the
    awards named."""
    top = list(ranking[:n])
    if not top:
        return 0.0
    return sum(1 for pid in top if pid in named) / len(top)


def award_percentile(ranking: Sequence[int], named: set[int]) -> float | None:
    """The mean percentile in the ranking of the named players it holds: 1.0 is
    the top, 0.0 the last. None when the ranking holds none of them."""
    size = len(ranking)
    found = [i for i, pid in enumerate(ranking) if pid in named]
    if not found:
        return None
    if size == 1:
        return 1.0
    return sum(1 - i / (size - 1) for i in found) / len(found)


def decade_shares(counts: Mapping[str, int]) -> dict[str, float]:
    total = sum(counts.values())
    return {decade: n / total for decade, n in counts.items()} if total else {}


def read_awards(path: Path) -> dict[tuple[str, str], set[int]]:
    """{(season, award): {person ids}} where `award` is 'All-Star', 'All-NBA',
    'MVP', 'DPOY', ... For 'All-NBA' only players named to a team count; a
    vote-only row (no result) is skipped."""
    out: dict[tuple[str, str], set[int]] = defaultdict(set)
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if not row["personId"]:
                continue
            award = row["award"]
            if award in {"MVP", "DPOY"} and row["winner"] != "True":
                continue
            if award == "All-NBA" and not row["result"]:
                continue
            out[(row["season"], award)].add(int(row["personId"]))
    return dict(out)

"""Summarise track 57 experiment results (results/*.json) as markdown tables.

    python scripts/ratings_summary.py --results DIR [--out FILE]

Two tracks: CURRENT (forecast + each season's top 20 against All-Star / All-NBA /
MVP) and ALL-TIME (era-normalised peaks: decade balance and career awards of the
top 50). A rule is RANKED only if it beats elo-mov-1 on the report window with
the 95% interval below 0; the rest are listed apart.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def _f(value, places=3, signed=False):
    if value is None:
        return ""
    return f"{value:+.{places}f}" if signed else f"{value:.{places}f}"


def current_score(r) -> float:
    y = r["yardstick"]
    return (y["allstar20_all"] + y["allnba_all"] + y["mvp_top5_all"]) / 3


def alltime_score(r) -> float:
    y = r["yardstick"]
    return y["alltime_z_allstar6_top50"] - y["alltime_z_max_decade_share"]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    rows = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(args.results.glob("*.json"))]
    errors = sorted(p.name for p in args.results.glob("*.error.txt"))
    out = [f"{len(rows)} configs scored; {len(errors)} failed ({', '.join(errors) or 'none'}).\n"]

    def table(title, selected, key):
        out.append(f"## {title}\n")
        out.append(
            "| Rule | dBrier vs elo | 95% CI | Seasons better | Overconf. | AllStar@20 | AllNBA pct | MVP top5 | Spread late/early | Score |"
        )
        out.append("|---|---|---|---|---|---|---|---|---|---|")
        for r in sorted(selected, key=key, reverse=True):
            y = r["yardstick"]
            ci = r["ci"] or ["", ""]
            sb = r["seasons_better"] or ["", ""]
            out.append(
                f"| {r['name']} | {_f(r['delta_brier_vs_elo_mov_1'], 5, True)} | {_f(ci[0], 4, True)} to {_f(ci[1], 4, True)} | "
                f"{sb[0]}/{sb[1]} | {_f(r['overconfidence'], 3, True)} | {_f(y['allstar20_all'], 3)} | {_f(y['allnba_all'], 3)} | "
                f"{_f(y['mvp_top5_all'], 2)} | {_f(y['spread_ratio'], 2)} | {_f(key(r), 3)} |"
            )
        out.append("")

    ranked = [r for r in rows if r["ranked"]]
    unranked = [r for r in rows if not r["ranked"]]
    table(
        "CURRENT track, ranked (beats elo-mov-1 with the interval below 0)", ranked, current_score
    )
    if unranked:
        table("CURRENT track, not ranked (forecast floor failed)", unranked, current_score)
    out.append("## ALL-TIME track (era-normalised peaks)\n")
    out.append(
        "| Rule | Max decade share | Top-50 with 6+ All-Star | Top-50 mean All-NBA | Top 10 |"
    )
    out.append("|---|---|---|---|---|")
    for r in sorted(rows, key=alltime_score, reverse=True):
        y = r["yardstick"]
        top = ", ".join(x[0] for x in r["alltime_lists"]["z"][:10])
        out.append(
            f"| {r['name']} | {_f(y['alltime_z_max_decade_share'], 2)} | {_f(y['alltime_z_allstar6_top50'], 2)} | "
            f"{_f(y['alltime_z_allnba_mean_top50'], 1)} | {top} |"
        )
    text = "\n".join(out) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

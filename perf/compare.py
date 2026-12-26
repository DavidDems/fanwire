"""python -m perf.compare: what changed between two runs of the same scenarios.

Exit code 0: compared, whatever the change. 1: the runs measured different things. 2: the input or
the call is not valid.
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from perf.analysis.evidence import Number, Run, load_run
from perf.analysis.files import InputError
from perf.analysis.metrics import OF_ITERATION, OF_REQUEST, TIMING, judged, routes, show, values


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m perf.compare", description=__doc__)
    parser.add_argument("base", type=Path, help="the run directory to compare with")
    parser.add_argument("head", type=Path, help="the run directory to judge")
    arguments = parser.parse_args(argv)
    try:
        base, head = load_run(arguments.base), load_run(arguments.head)
    except InputError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    if found := differences(base, head):
        print("These runs cannot be compared:")
        for difference in found:
            print(f"- {difference}")
        return 1
    print(f"base: {_describe(base)}")
    print(f"head: {_describe(head)}")
    print("Counts are the largest of all samples, timings the median.")
    for scenario_id in sorted(base.scenarios):
        print("\n".join(["", *_scenario_lines(scenario_id, base, head)]))
    return 0


def differences(base: Run, head: Run) -> list[str]:
    """Why the two runs did not measure the same thing."""
    found = []
    for scenario_id in sorted(base.scenarios.keys() | head.scenarios.keys()):
        if scenario_id not in base.scenarios or scenario_id not in head.scenarios:
            owner = "base" if scenario_id in base.scenarios else "head"
            found.append(f"scenario {scenario_id} is only in {owner}")
            continue
        for key in ("sha256", "iterations"):
            old = getattr(base.scenarios[scenario_id], key)
            new = getattr(head.scenarios[scenario_id], key)
            found += _difference(f"scenario {scenario_id}: {key}", old, new)
    key = "instrumentation_version"
    found += _difference(key, base.meta[key], head.meta[key])
    old_counts, new_counts = base.meta["seed_counts"], head.meta["seed_counts"]
    if old_counts is None or new_counts is None:
        return [*found, *_difference("seed_counts", old_counts, new_counts)]
    for table in sorted(old_counts.keys() | new_counts.keys()):
        found += _difference(
            f"seed_counts: rows in {table}", old_counts.get(table), new_counts.get(table)
        )
    return found


def _difference(name: str, base: object, head: object) -> list[str]:
    # Two values that nobody could read are not known to be the same.
    if base == head and base is not None:
        return []
    old, new = ("unknown" if value is None else value for value in (base, head))
    return [f"{name} is {old} in base and {new} in head"]


def _describe(run: Run) -> str:
    changes = " with uncommitted changes" if run.meta["dirty"] else ""
    return f"commit {run.meta['commit']}{changes}, started {run.meta['started_at']}"


def _scenario_lines(scenario_id: str, base: Run, head: Run) -> list[str]:
    lines = [
        f"{scenario_id}  {name} has no completed iteration"
        for name, run in (("base", base), ("head", head))
        if not run.samples_of(scenario_id)
    ]
    places: list[tuple[str | None, str]] = [(None, metric) for metric in OF_ITERATION]
    all_samples = base.samples_of(scenario_id) + head.samples_of(scenario_id)
    places += [(route, metric) for route in routes(all_samples) for metric in OF_REQUEST]
    for route, metric in places:
        line = _value_line(scenario_id, route, metric, base, head)
        if line is not None:
            lines.append(line)
    return lines


def _value_line(
    scenario_id: str, route: str | None, metric: str, base: Run, head: Run
) -> str | None:
    old_values = values(base.samples_of(scenario_id), metric, route)
    new_values = values(head.samples_of(scenario_id), metric, route)
    old, new = judged(metric, old_values), judged(metric, new_values)
    if route is None and old is None and new is None:
        return None  # An API scenario has no JavaScript.
    line = f"{scenario_id}  {route or 'whole iteration'}  {metric}  "
    line += f"base {_show(old, old_values)}  head {_show(new, new_values)}"
    if old is None or new is None:
        return line
    change = show(new - old)
    line += f"  change {change if change.startswith('-') else f'+{change}'}"
    if metric != TIMING:
        return line
    known = [value for value in old_values if value is not None]
    low, high = min(known), max(known)
    noise = ", within noise" if low <= new <= high else ""
    return f"{line}  (base samples {show(low)} to {show(high)}{noise})"


def _show(value: Number | None, found: Sequence[Number | None]) -> str:
    if value is not None:
        return show(value)
    return "not reported" if found else "never requested"


if __name__ == "__main__":
    sys.exit(main())

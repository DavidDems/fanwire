"""python -m perf.check: judge a run by its budgets, or a change to the budgets themselves.

Exit code 0: passed, perhaps with warnings. 1: failed. 2: the input or the call is not valid.
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from perf.analysis.budgets import Budget, ScenarioBudgets, load_budgets
from perf.analysis.evidence import Run, Sample, load_run
from perf.analysis.files import InputError
from perf.analysis.metrics import judged, routes, show, values
from perf.analysis.shrunk import weakened
from perf.analysis.traces import walk

LABELS = {"hard": "FAIL", "warn": "WARNING", "info": "INFO"}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m perf.check", description=__doc__)
    parser.add_argument("run", type=Path, nargs="?", help="the run directory to judge")
    parser.add_argument("--budgets", type=Path, default=Path("perf/budgets.json"))
    parser.add_argument(
        "--shrunk",
        type=Path,
        nargs=2,
        metavar=("BASE", "HEAD"),
        help="two repository directories: fail when HEAD measures less or allows more than BASE",
    )
    arguments = parser.parse_args(argv)
    if (arguments.run is None) == (arguments.shrunk is None):
        parser.error("give either a run directory or --shrunk")

    try:
        if arguments.shrunk:
            findings = [("hard", text) for text in weakened(*arguments.shrunk)]
        else:
            findings = check_run(load_run(arguments.run), load_budgets(arguments.budgets))
    except InputError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for level, text in findings:
        print(f"{LABELS[level]} {text}")
    failed = any(level == "hard" for level, _ in findings)
    print("Failed." if failed else "Passed.")
    return 1 if failed else 0


def check_run(run: Run, budgets: dict[str, ScenarioBudgets]) -> list[tuple[str, str]]:
    """What is wrong, as (level, text) pairs."""
    findings = [
        ("info", f"{scenario_id}: not judged, because the budgets file does not name it")
        for scenario_id in run.scenarios.keys() - budgets.keys()
    ]
    for scenario_id, entry in budgets.items():
        samples = run.samples_of(scenario_id)
        if samples:
            findings += _missing(scenario_id, entry, samples)
            for budget in entry.budgets:
                findings += _judge(scenario_id, budget, samples)
        else:
            findings.append(("hard", f"{scenario_id}: the run has no completed iteration of it"))
    return sorted(findings, key=lambda finding: (list(LABELS).index(finding[0]), finding[1]))


def _missing(
    scenario_id: str, entry: ScenarioBudgets, samples: list[Sample]
) -> list[tuple[str, str]]:
    problems = []
    if lost := sum(len(sample.trace.uncorrelated) for sample in samples):
        problems.append(
            f"{scenario_id}: {lost} uncorrelated spans fit nowhere in their traces, "
            "so a statement count could be too low"
        )
    budgeted = {budget.route for budget in entry.budgets if budget.route is not None}
    requested = set(routes(samples))
    problems += [
        f"{scenario_id} {route}: the route was never requested during the measurement"
        for route in (budgeted | entry.expect_spans.keys()) - requested
    ]
    for route in entry.expect_spans.keys() & requested:
        problems += [
            f"{scenario_id} {route}: the expected span {name} is missing"
            for name in set(entry.expect_spans[route]) - _span_names(samples, route)
        ]
    return [("hard", problem) for problem in problems]


def _span_names(samples: list[Sample], route: str) -> set[str]:
    # Only the backend's: a runner span's name is not the application's work.
    return {
        span.name
        for sample in samples
        for request in sample.measured_requests
        if request.route == route
        for _, span in walk(sample.trace.spans[request.span_id])
        if span.clock == "backend"
    }


def _judge(scenario_id: str, budget: Budget, samples: list[Sample]) -> list[tuple[str, str]]:
    found = values(samples, budget.metric, budget.route)
    if not found:
        return []  # The missing route is reported once, by _missing.
    place = scenario_id if budget.route is None else f"{scenario_id} {budget.route}"
    limit = f"{place}: {budget.metric} budget {show(budget.max)}"
    measured = judged(budget.metric, found)
    if measured is None:
        return [(budget.level, f"{limit}, but the run did not report it for every sample")]
    if measured > budget.max:
        return [(budget.level, f"{limit}, measured {show(measured)}")]
    return []


if __name__ == "__main__":
    sys.exit(main())

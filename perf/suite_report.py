"""python -m perf.suite_report: rank where the test suites' own time goes.

    python -m perf.suite_report perf/results/suites/backend.json --out perf/results/suite-report

Reads the files that perf/suites/ writes during every test run, and writes summary.md and
suites.json. `--against <suites.json>` adds a comparison with an earlier report.
Exit code 0: written. 2: the input or the call is not valid, and nothing was written.
"""

import argparse
import json
import sys
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from perf.analysis.files import InputError, read_json

SLOWEST = 20


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m perf.suite_report", description=__doc__)
    parser.add_argument("timings", type=Path, nargs="+", help="files that perf/suites/ wrote")
    parser.add_argument("--out", type=Path, required=True, help="where to write the report")
    parser.add_argument("--commit", default="", help="the measured commit")
    parser.add_argument("--against", type=Path, help="an earlier suites.json")
    arguments = parser.parse_args(argv)
    try:
        suites = sorted(map(_load, arguments.timings), key=lambda suite: -suite["wall_s"])
        earlier = read_json(arguments.against)["suites"] if arguments.against else {}
        summary = _summary(suites, earlier)
    except (InputError, KeyError, TypeError) as error:
        print(f"not reported: {error}", file=sys.stderr)
        return 2
    meta = {
        "commit": arguments.commit,
        "started_at": min(suite["started_at"] for suite in suites),
    }
    report = {"schema": 1, "meta": meta, "suites": {s["suite"]: _compact(s) for s in suites}}
    arguments.out.mkdir(parents=True, exist_ok=True)
    _write(arguments.out / "suites.json", json.dumps(report, indent=1) + "\n")
    _write(arguments.out / "summary.md", summary)
    print(arguments.out / "summary.md")
    return 0


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def _load(path: Path) -> dict[str, Any]:
    timings = read_json(path)
    if timings.get("schema") != 1:
        raise InputError(f"{path}: not a schema 1 timing file")
    if not isinstance(timings.get("wall_s"), (int, float)):
        raise InputError(f"{path}: wall_s is not a number")
    if not timings.get("files"):
        raise InputError(f"{path}: no test ran")
    return timings


def _seconds(file: dict[str, Any]) -> float:
    return sum(file["phases"].values())


def _slowest_files(suite: dict[str, Any]) -> list[dict[str, Any]]:
    return sorted(suite["files"], key=lambda file: (-_seconds(file), file["file"]))


def _slowest_tests(suite: dict[str, Any]) -> list[dict[str, Any]]:
    return sorted(suite["tests"], key=lambda test: (-test["seconds"], test["id"]))[:SLOWEST]


def _phases(suite: dict[str, Any]) -> dict[str, float]:
    totals: dict[str, float] = defaultdict(float)
    for file in suite["files"]:
        for name, value in file["phases"].items():
            totals[name] += value
    return dict(sorted(totals.items(), key=lambda item: -item[1]))


def _compact(suite: dict[str, Any]) -> dict[str, Any]:
    return {
        "passed": suite["passed"],
        "wall_s": suite["wall_s"],
        "tests": sum(file["tests"] for file in suite["files"]),
        "phases": {name: round(value, 1) for name, value in _phases(suite).items()},
        "files": _slowest_files(suite),
        "slowest_tests": _slowest_tests(suite),
    }


def _summary(suites: list[dict[str, Any]], earlier: dict[str, Any]) -> str:
    lines = ["# Where the test time goes", ""]
    if earlier:
        lines += ["| Suite | Before (s) | After (s) | Change |", "| --- | ---: | ---: | ---: |"]
        for suite in suites:
            if suite["suite"] in earlier:
                before, after = earlier[suite["suite"]]["wall_s"], suite["wall_s"]
                change = (after - before) / before
                lines.append(f"| {suite['suite']} | {before:.1f} | {after:.1f} | {change:+.0%} |")
        lines += ["", "Compare only runs from the same kind of computer.", ""]
    for suite in suites:
        lines += _suite_section(suite)
    return "\n".join(lines)


def _suite_section(suite: dict[str, Any]) -> list[str]:
    phases = _phases(suite)
    work = sum(phases.values())
    count = sum(file["tests"] for file in suite["files"])
    wall = suite["wall_s"]
    lines = [
        f"## {suite['suite']}: {wall / 60:.1f} min",
        "",
        f"{count} tests in {len(suite['files'])} files.",
        f"{work:.0f} s of work in {wall:.0f} s, so about {work / (wall or 1):.1f} at a time.",
        "",
    ]
    if not suite["passed"]:
        lines += ["The suite did not pass, so these times may be short.", ""]
    lines += ["| Phase | Seconds | Share |", "| --- | ---: | ---: |"]
    lines += [f"| {name} | {s:.1f} | {s / (work or 1):.0%} |" for name, s in phases.items()]
    lines += ["", "| Slowest files | Tests | Seconds | Mostly |", "| --- | ---: | ---: | --- |"]
    for file in _slowest_files(suite)[:SLOWEST]:
        mostly = max(file["phases"], key=lambda name: file["phases"][name])
        lines.append(f"| {file['file']} | {file['tests']} | {_seconds(file):.1f} | {mostly} |")
    lines += ["", "| Slowest tests | Seconds |", "| --- | ---: |"]
    for test in _slowest_tests(suite):
        name = test["id"].replace("|", "\\|").replace("\n", " ")
        lines.append(f"| {name} | {test['seconds']:.1f} |")
    return [*lines, ""]


if __name__ == "__main__":
    sys.exit(main())

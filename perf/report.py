"""python -m perf.report: turn a run directory into summary.md, bottlenecks.json and waterfalls.

Exit code 0: written. 2: the input or the call is not valid, and nothing was written.
"""

import argparse
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from perf.analysis.aggregate import aggregate, to_json
from perf.analysis.bottlenecks import FORMULA, Bottleneck, rank
from perf.analysis.budgets import load_budgets
from perf.analysis.evidence import Number, Run, load_run
from perf.analysis.files import InputError, read_json
from perf.analysis.metrics import fingerprint
from perf.analysis.sql import without_literals
from perf.analysis.summary import NOT_MEASURED, Report, summary
from perf.analysis.waterfall import waterfall


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m perf.report", description=__doc__)
    parser.add_argument("run", type=Path, help="the run directory")
    parser.add_argument("--out", type=Path, required=True, help="where to write the report")
    parser.add_argument("--budgets", type=Path, default=Path("perf/budgets.json"))
    parser.add_argument("--annotations", type=Path, default=Path("perf/annotations.json"))
    arguments = parser.parse_args(argv)
    try:
        files = build(
            load_run(arguments.run),
            _load_weights(arguments.budgets),
            _load_notes(arguments.annotations),
        )
    except InputError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    arguments.out.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (arguments.out / name).write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {arguments.out / 'summary.md'}")
    return 0


def build(run: Run, weights: Mapping[str, Number], notes: Mapping[str, str]) -> dict[str, str]:
    """The text of every file of the report, by name."""
    aggregates = {
        scenario_id: aggregate(sample.trace for sample in samples)
        for scenario_id in run.scenarios
        if (samples := run.samples_of(scenario_id))
    }
    by_trace = {sample.trace.trace_id: sample for sample in run.samples}
    typical = {key: by_trace[stats["typical"]] for key, stats in aggregates.items()}
    bottlenecks = rank(run, typical, weights)
    waterfalls = {key: f"waterfall-{key}.txt" for key in typical}
    report = Report(
        run=run,
        aggregates=aggregates,
        bottlenecks=bottlenecks,
        weights=weights,
        notes=notes,
        statement_texts=_statement_texts(run),
        waterfalls=waterfalls,
    )
    commit = run.meta["commit"] or "unknown"
    return {
        "summary.md": summary(report),
        "bottlenecks.json": to_json(_registry(run, bottlenecks)) + "\n",
        **{waterfalls[key]: waterfall(key, commit, sample) for key, sample in typical.items()},
    }


def _registry(run: Run, bottlenecks: Sequence[Bottleneck]) -> dict[str, object]:
    return {
        "schema": 1,
        "run": {key: run.meta[key] for key in ("commit", "dirty", "started_at")},
        "formula": FORMULA,
        "bottlenecks": [bottleneck.to_json() for bottleneck in bottlenecks],
        "not_measured": [{"component": name, "kind": "uninstrumented"} for name in NOT_MEASURED],
    }


def _statement_texts(run: Run) -> dict[str, str]:
    return {
        statement: without_literals(span.attributes.get("db.query.text", ""))
        for sample in run.samples
        for span in sample.trace.spans.values()
        if (statement := fingerprint(span)) is not None
    }


def _load_weights(path: Path) -> dict[str, Number]:
    if not path.exists():
        return {}
    return {scenario_id: entry.weight for scenario_id, entry in load_budgets(path).items()}


def _load_notes(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    notes = read_json(path)
    if not all(isinstance(note, str) for note in notes.values()):
        raise InputError(f"{path}: a note is not text")
    return notes


if __name__ == "__main__":
    sys.exit(main())

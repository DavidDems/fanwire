"""Statistics over the traces of one scenario.

Percentiles are of the root's duration only. Percentiles of components do not add up to anything
real, so component times are read from the two traces that the result names.
"""

import json
from collections import defaultdict
from collections.abc import Iterable
from typing import TypedDict

from perf.analysis.traces import Trace

MIN_P95_SAMPLES = 20


class Durations(TypedDict):
    min: int
    median: int
    p95: int | None
    max: int


class RepeatedStatement(TypedDict):
    fingerprint: str
    count: int
    total_ns: int


class RepeatedStatements(TypedDict):
    typical: list[RepeatedStatement]
    slow: list[RepeatedStatement]


class Aggregate(TypedDict):
    count: int
    duration_ns: Durations
    p95_reason: str | None
    typical: str
    slow: str
    repeated_statements: RepeatedStatements


def aggregate(traces: Iterable[Trace]) -> Aggregate:
    by_id = sorted(traces, key=lambda trace: trace.trace_id)
    if not by_id:
        raise ValueError("there are no traces to aggregate")

    durations = sorted(trace.root.duration_ns for trace in by_id)
    median = _nearest_rank(durations, 50)
    enough = len(durations) >= MIN_P95_SAMPLES
    p95 = _nearest_rank(durations, 95) if enough else None
    slow_duration = durations[-1] if p95 is None else p95

    # Nearest rank always picks a sample, so a trace with exactly that duration exists.
    typical = next(trace for trace in by_id if trace.root.duration_ns == median)
    slow = next(trace for trace in by_id if trace.root.duration_ns == slow_duration)
    return {
        "count": len(durations),
        "duration_ns": {"min": durations[0], "median": median, "p95": p95, "max": durations[-1]},
        "p95_reason": (
            None if enough else f"{len(durations)} samples; p95 needs at least {MIN_P95_SAMPLES}"
        ),
        "typical": typical.trace_id,
        "slow": slow.trace_id,
        "repeated_statements": {
            "typical": _repeated_statements(typical),
            "slow": _repeated_statements(slow),
        },
    }


def to_json(value: object) -> str:
    """Canonical JSON: equal values give identical text."""
    return json.dumps(value, sort_keys=True, indent=2)


def _nearest_rank(ordered: list[int], percent: int) -> int:
    # Sample number ceil(percent * n / 100), counted from 1, without a float.
    rank = (percent * len(ordered) + 99) // 100
    return ordered[rank - 1]


def _repeated_statements(trace: Trace) -> list[RepeatedStatement]:
    """Statements that ran more than once. Runs that overlap each count in full."""
    runs: defaultdict[str, list[int]] = defaultdict(list)
    for span in trace.spans.values():
        fingerprint = span.attributes.get("db.query.fingerprint")
        if fingerprint is not None:
            runs[fingerprint].append(span.duration_ns)
    repeated: list[RepeatedStatement] = [
        {"fingerprint": fingerprint, "count": len(times), "total_ns": sum(times)}
        for fingerprint, times in runs.items()
        if len(times) > 1
    ]
    return sorted(repeated, key=lambda s: (-s["total_ns"], s["fingerprint"]))

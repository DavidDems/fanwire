"""Reads span records and builds one tree per trace, in integer nanoseconds."""

import json
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from operator import attrgetter
from pathlib import Path
from typing import Any, Literal

type Record = dict[str, Any]
type Position = Literal["measured", "estimated", "uncorrelated"]

RECORD_KEYS = {
    "trace_id",
    "span_id",
    "parent_id",
    "name",
    "clock",
    "start_ns",
    "end_ns",
    "status",
    "attributes",
}


class TraceError(ValueError):
    """A span file or a trace that cannot be analysed."""


# Compared by identity and printed without children: both would otherwise recurse down the tree.
@dataclass(frozen=True, slots=True, eq=False)
class Span:
    span_id: str
    parent_id: str | None
    name: str
    clock: str
    start_ns: int
    end_ns: int
    status: str
    attributes: dict[str, Any]
    position: Position
    children: list["Span"] = field(default_factory=list, repr=False)

    @property
    def duration_ns(self) -> int:
        return self.end_ns - self.start_ns


@dataclass(frozen=True, slots=True, eq=False)
class Trace:
    trace_id: str
    root: Span
    spans: dict[str, Span]
    # Spans with no place in the tree, by id in id order. They keep their recorded times and
    # have no children linked.
    uncorrelated_spans: dict[str, Span]

    @property
    def uncorrelated(self) -> list[str]:
        return list(self.uncorrelated_spans)


def load(paths: Iterable[Path]) -> list[Trace]:
    """Every trace in the files, in trace id order. A trace may be split between files."""
    traces: defaultdict[str, dict[str, Record]] = defaultdict(dict)
    for path in paths:
        with path.open("rb") as lines:
            for number, line in enumerate(lines, start=1):
                try:
                    record = _parse(line)
                    records = traces[record["trace_id"]]
                    if record["span_id"] in records:
                        raise TraceError(f"duplicate span id {record['span_id']!r}")
                except ValueError as error:
                    raise TraceError(f"{path}:{number}: {error}") from error
                records[record["span_id"]] = record
    return [_build(trace_id, records) for trace_id, records in sorted(traces.items())]


def exclusive_ns(span: Span) -> int:
    """The span's duration minus the union of its children, each clipped to the span."""
    uncovered = 0
    covered_to = span.start_ns
    for child in sorted(span.children, key=attrgetter("start_ns")):
        if child.start_ns > covered_to:
            uncovered += min(child.start_ns, span.end_ns) - covered_to
        covered_to = max(covered_to, min(child.end_ns, span.end_ns))
    return uncovered + span.end_ns - covered_to


def walk(top: Span) -> Iterator[tuple[int, Span]]:
    """The span and everything below it, each parent first, with the depth. Siblings by start."""
    pending = [(0, top)]
    while pending:
        depth, span = pending.pop()
        yield depth, span
        later_first = sorted(
            span.children, key=lambda child: (child.start_ns, child.span_id), reverse=True
        )
        pending.extend((depth + 1, child) for child in later_first)


def _parse(line: bytes) -> Record:
    record = json.loads(line)
    if not isinstance(record, dict):
        raise TraceError("not a JSON object")
    if record.keys() != RECORD_KEYS:
        raise TraceError(f"missing or unknown keys: {sorted(record.keys() ^ RECORD_KEYS)}")
    for key in ("trace_id", "span_id", "name", "clock"):
        if not isinstance(record[key], str):
            raise TraceError(f"{key} is not text")
    if not isinstance(record["parent_id"], str | None):
        raise TraceError("parent_id is neither text nor null")
    for key in ("start_ns", "end_ns"):
        # Not isinstance: a bool is an int.
        if type(record[key]) is not int:
            raise TraceError(f"{key} is not an integer")
    if record["end_ns"] < record["start_ns"]:
        raise TraceError("the span ends before it starts")
    if record["status"] not in ("ok", "error"):
        raise TraceError("status is neither ok nor error")
    if not isinstance(record["attributes"], dict):
        raise TraceError("attributes is not an object")
    return record


def _build(trace_id: str, records: dict[str, Record]) -> Trace:
    roots = [record for record in records.values() if record["parent_id"] is None]
    if len(roots) != 1:
        raise TraceError(f"trace {trace_id!r} has {len(roots)} roots instead of one")

    # In id order, so that the tree does not depend on the order of the input.
    children_of: defaultdict[str, list[Record]] = defaultdict(list)
    for _, record in sorted(records.items()):
        if record["parent_id"] is not None:
            children_of[record["parent_id"]].append(record)
    _refuse_cycles(trace_id, records, children_of)

    root = _span(roots[0], 0, "measured")
    spans = _place(root, children_of)
    unplaced = sorted(records.keys() - spans.keys())
    return Trace(
        trace_id=trace_id,
        root=root,
        spans=spans,
        uncorrelated_spans={i: _span(records[i], 0, "uncorrelated") for i in unplaced},
    )


def _refuse_cycles(
    trace_id: str, records: dict[str, Record], children_of: dict[str, list[Record]]
) -> None:
    # Every span hangs below the root or an orphan, unless its ancestors form a cycle.
    pending = [i for i, record in records.items() if record["parent_id"] not in records]
    reached = 0
    while pending:
        reached += 1
        pending.extend(child["span_id"] for child in children_of.get(pending.pop(), ()))
    if reached != len(records):
        raise TraceError(f"trace {trace_id!r} has a parent cycle")


def _place(root: Span, children_of: dict[str, list[Record]]) -> dict[str, Span]:
    """Link every span that has a position below the root, and return them by id."""
    spans = {root.span_id: root}
    pending = [(root, 0)]
    while pending:
        parent, parent_shift = pending.pop()
        for record in children_of.get(parent.span_id, ()):
            shift, position = parent_shift, parent.position
            if record["clock"] != parent.clock:
                slack = parent.duration_ns - (record["end_ns"] - record["start_ns"])
                if slack < 0:
                    continue
                # The clocks share no zero, so only the duration can be trusted. The middle
                # assumes that the time before and after the child (the network) is equal.
                shift = parent.start_ns + slack // 2 - record["start_ns"]
                position = "estimated"
            child = _span(record, shift, position)
            parent.children.append(child)
            spans[child.span_id] = child
            pending.append((child, shift))
    return spans


def _span(record: Record, shift: int, position: Position) -> Span:
    return Span(
        span_id=record["span_id"],
        parent_id=record["parent_id"],
        name=record["name"],
        clock=record["clock"],
        start_ns=record["start_ns"] + shift,
        end_ns=record["end_ns"] + shift,
        status=record["status"],
        attributes=record["attributes"],
        position=position,
    )

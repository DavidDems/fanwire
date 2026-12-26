"""Builds span records for the trace-analysis tests, in the format of the PERF-003 contract."""

import json

from perf.analysis.traces import load


def span(
    span_id,
    start_ns,
    end_ns,
    parent=None,
    *,
    trace="t1",
    clock="browser",
    status="ok",
    attributes=None,
):
    """One record with exactly the nine keys of the contract; no parent makes it a root."""
    return {
        "trace_id": trace,
        "span_id": span_id,
        "parent_id": parent,
        "name": f"name of {span_id}",
        "clock": clock,
        "start_ns": start_ns,
        "end_ns": end_ns,
        "status": status,
        "attributes": attributes or {},
    }


def write_spans(path, records):
    path.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")
    return path


def load_all(tmp_path, records):
    return load([write_spans(tmp_path / "spans.jsonl", records)])


def load_one(tmp_path, *records):
    (trace,) = load_all(tmp_path, records)
    return trace

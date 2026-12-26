"""The runner's evidence loads into the trace analysis (PERF-004 criteria 4, 6, 7 and 9)."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

# isort: split
from perf.analysis.traces import load

SCRIPT = Path(__file__).with_name("write-sample-evidence.mjs")


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_every_backend_span_hangs_below_the_request_that_caused_it(tmp_path):
    out = tmp_path / "run"
    result = subprocess.run(
        ["node", str(SCRIPT), str(out)], capture_output=True, text=True, timeout=30, check=False
    )
    assert result.returncode == 0, result.stderr

    samples = json.loads((out / "run.json").read_text(encoding="utf-8"))["samples"]
    traces = {trace.trace_id: trace for trace in load([out / "spans.jsonl"])}

    assert [sample["completed"] for sample in samples] == [True, False, True]
    requests = [request for sample in samples for request in sample["requests"]]
    assert len(requests) == 6
    # Each iteration has a setup trace and a measured one.
    assert len(traces) == 6
    assert {request["trace_id"] for request in requests} == set(traces)
    for sample in samples:
        assert not traces[sample["trace_id"]].uncorrelated
        for request in sample["requests"]:
            trace = traces[request["trace_id"]]
            assert (trace.trace_id == sample["trace_id"]) == request["measured"]
            assert trace.root.clock == "runner"
            span = trace.spans[request["span_id"]]
            assert span.parent_id == trace.root.span_id
            # The hanging request never finished on the server, so it has no span there.
            answered = sample["completed"] or not request["measured"]
            assert [child.clock for child in span.children] == ["backend"] * answered

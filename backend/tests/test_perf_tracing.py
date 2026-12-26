"""Request tracing for local performance runs (PERF-002, ADR 0061 items 2 and 3).

`app.main` reads the two variables once, at import, so every case here is a
small program in its own Python process: it imports `app.main` under a chosen
environment, adds a probe route, drives it with `TestClient` and is then judged
by what it returned and by the span files it left behind.

Each program ends with `os._exit`, which skips every exit hook: a span that is
in the file was written when it finished, as a killed server needs.

The other two test_perf_tracing_*.py files use the helpers below.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]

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

# Variables that would change what a probe program does. Each is removed from
# the inherited environment, then set only by the case that wants it.
_CONTROLLED = re.compile(
    r"PERF_|ENVIRONMENT$|OTEL_|FASTAPI_OTEL|AWS_LAMBDA_FUNCTION_NAME$|POST_EVENT_BUS_NAME$"
)

# Nothing listens here; a program that uses the database passes its own URL.
_NO_DATABASE = "postgresql+psycopg://nobody:nothing@127.0.0.1:1/none"

# `warnings` holds every log record of WARNING or above the process creates,
# whichever logger, handler or stream it goes to.
PRELUDE = """
import json, logging, os, sys

warnings = []
_make_record = logging.getLogRecordFactory()

def _recording_factory(*args, **kwargs):
    record = _make_record(*args, **kwargs)
    if record.levelno >= logging.WARNING:
        warnings.append(record.getMessage())
    return record

logging.setLogRecordFactory(_recording_factory)

def finish(**result):
    result["pid"] = os.getpid()
    with open(os.environ["PROBE_RESULT"], "w", encoding="utf-8") as f:
        json.dump(result, f)
    sys.stdout.flush()
    os._exit(0)
"""


def run_program(source: str, workdir: Path, env: Mapping[str, str]) -> dict[str, Any]:
    """Runs PRELUDE + source in a new process and returns what it gave `finish`."""
    workdir.mkdir(parents=True, exist_ok=True)
    result_path = workdir / "result.json"
    inherited = {k: v for k, v in os.environ.items() if not _CONTROLLED.match(k)}
    completed = subprocess.run(
        [sys.executable, "-c", PRELUDE + source],
        # Not the backend directory: a developer's .env there must not apply.
        cwd=workdir,
        env={
            **inherited,
            "PYTHONPATH": str(BACKEND_ROOT),
            "DATABASE_URL": _NO_DATABASE,
            "PROBE_RESULT": str(result_path),
            **env,
        },
        capture_output=True,
        text=True,
        timeout=90,
        check=False,
    )
    assert result_path.exists(), (
        f"the probe program did not finish (exit {completed.returncode})\n"
        f"{completed.stdout[-3000:]}\n{completed.stderr[-3000:]}"
    )
    return json.loads(result_path.read_text(encoding="utf-8"))


def read_records(trace_dir: Path) -> list[dict[str, Any]]:
    """Every span record in the directory, from every process's file."""
    return [
        json.loads(line)
        for path in sorted(trace_dir.glob("spans-*.jsonl"))
        for line in path.read_text(encoding="utf-8").splitlines()
    ]


def trace_of(records: Iterable[dict[str, Any]], trace_id: str) -> list[dict[str, Any]]:
    """One trace's spans in start order; a trace with none is a failure."""
    spans = [record for record in records if record["trace_id"] == trace_id]
    assert spans, f"no span was recorded for trace {trace_id}"
    return sorted(spans, key=lambda span: span["start_ns"])


def server_span(spans: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """The trace's one server span: the only one that knows the HTTP method."""
    found = [span for span in spans if "http.request.method" in span["attributes"]]
    assert len(found) == 1, f"expected one server span, got {found}"
    return found[0]


# ------------------------------------------------------------------ tracing off


# The three global providers are stood in for only after the import is judged.
# FastAPI asks a configured global provider for a tracer, meter or logger
# unless that signal is switched off, so an untouched stand-in is the proof.
_OFF_PROGRAM = """
import app.main

def sdk_modules():
    return sorted(m for m in sys.modules if (m + ".").startswith("opentelemetry.sdk."))

sdk_after_import = sdk_modules()

from unittest.mock import Mock

from fastapi.testclient import TestClient
from opentelemetry import _logs, metrics, trace

from app.dependencies import _get_session_factory

tracers, meters, loggers = Mock(), Mock(), Mock()
trace.set_tracer_provider(tracers)
metrics.set_meter_provider(meters)
_logs.set_logger_provider(loggers)

@app.main.app.get("/probe/boom")
def boom():
    raise RuntimeError("boom")

client = TestClient(app.main.app, raise_server_exceptions=False)
statuses = [client.get("/health").status_code, client.get("/probe/boom").status_code]
finish(
    statuses=statuses,
    sdk_after_import=sdk_after_import,
    sdk_after_requests=sdk_modules(),
    consulted={
        "tracing": tracers.get_tracer.call_count,
        "metrics": meters.get_meter.call_count,
        "logs": loggers.get_logger.call_count,
    },
    pool=type(_get_session_factory().kw["bind"].pool).__name__,
)
"""

_OFF_ENVIRONMENTS = {
    "unset": {},
    "empty": {"PERF_TRACE_DIR": ""},
    "perf-without-a-directory": {"ENVIRONMENT": "perf"},
    "perf-with-an-empty-directory": {"ENVIRONMENT": "perf", "PERF_TRACE_DIR": ""},
}


@pytest.fixture(scope="module")
def off_runs(tmp_path_factory):
    root = tmp_path_factory.mktemp("off")
    with ThreadPoolExecutor(len(_OFF_ENVIRONMENTS)) as executor:
        futures = {
            case: executor.submit(run_program, _OFF_PROGRAM, root / case, env)
            for case, env in _OFF_ENVIRONMENTS.items()
        }
        return root, {case: future.result() for case, future in futures.items()}


@pytest.mark.parametrize("case", _OFF_ENVIRONMENTS)
def test_without_a_trace_directory_no_signal_is_on_and_the_sdk_is_not_imported(off_runs, case):
    root, results = off_runs
    result = results[case]

    assert result["statuses"] == [200, 500]
    assert result["sdk_after_import"] == []
    assert result["sdk_after_requests"] == []
    assert result["consulted"] == {"tracing": 0, "metrics": 0, "logs": 0}
    assert result["pool"] == "QueuePool", "the engine is the one every other environment uses"
    assert list((root / case).rglob("*.jsonl")) == []


# ------------------------------------------------------------------ fails closed


_IMPORT_PROGRAM = """
try:
    import app.main
except Exception as exc:
    finish(error=str(exc))
finish(error=None)
"""

_REFUSED_ENVIRONMENTS = {
    "unset": None,
    "empty": "",
    "capitalised": "Perf",
    "trailing-space": "perf ",
    "leading-space": " perf",
    "production": "production",
}


@pytest.fixture(scope="module")
def refused_imports(tmp_path_factory):
    root = tmp_path_factory.mktemp("refused")

    def run(case: str, environment: str | None) -> dict[str, Any]:
        trace_dir = root / case / "traces"
        trace_dir.mkdir(parents=True)
        env = {"PERF_TRACE_DIR": str(trace_dir)}
        if environment is not None:
            env["ENVIRONMENT"] = environment
        return run_program(_IMPORT_PROGRAM, root / case, env)

    with ThreadPoolExecutor(len(_REFUSED_ENVIRONMENTS)) as executor:
        futures = {
            case: executor.submit(run, case, environment)
            for case, environment in _REFUSED_ENVIRONMENTS.items()
        }
        return {case: future.result() for case, future in futures.items()}


@pytest.mark.parametrize("case", _REFUSED_ENVIRONMENTS)
def test_a_trace_directory_outside_perf_stops_the_import(refused_imports, case):
    error = refused_imports[case]["error"]

    assert error is not None, "app.main was imported with PERF_TRACE_DIR set outside perf"
    assert "PERF_TRACE_DIR" in error
    # On its own, not as part of another word.
    assert re.search(r"\bENVIRONMENT\b", error)


# ------------------------------------------------------------------ span records


_TRACE_ID = "4bf92f3577b34da6a3ce929d0e0e4736"
_CALLER_SPAN_ID = "00f067aa0ba902b7"
_EARLIER_LINE = '{"earlier": "line"}'

_ON_PROGRAM = """
from pathlib import Path

if os.environ.get("PROBE_EARLIER_LINE"):
    own_file = Path(os.environ["PERF_TRACE_DIR"], f"spans-{os.getpid()}.jsonl")
    own_file.write_text(os.environ["PROBE_EARLIER_LINE"] + "\\n", encoding="utf-8")

from fastapi.testclient import TestClient
from opentelemetry import trace

from app.main import app

@app.get("/probe/items/{item_id}")
def read_item(item_id: str):
    return {"item": item_id}

client = TestClient(app)
answers = [
    client.get("/probe/items/a", headers={"traceparent": os.environ["PROBE_TRACEPARENT"]}),
    client.get("/probe/items/b"),
    client.get("/probe/items/c"),
]
provider = type(trace.get_tracer_provider())
finish(
    answers=[[a.status_code, a.json()] for a in answers],
    global_provider=f"{provider.__module__}.{provider.__name__}",
    warnings=warnings,
)
"""


@dataclass(frozen=True)
class TracedRun:
    trace_dir: Path
    first: dict[str, Any]
    second: dict[str, Any]

    def lines(self, result: dict[str, Any]) -> list[str]:
        path = self.trace_dir / f"spans-{result['pid']}.jsonl"
        assert path.exists(), f"{path.name} was not written"
        return path.read_text(encoding="utf-8").splitlines()

    def records(self) -> list[dict[str, Any]]:
        """The first process's spans."""
        return [json.loads(line) for line in self.lines(self.first)]


@pytest.fixture(scope="module")
def traced(tmp_path_factory):
    """Two processes tracing into one directory; the second finds a line in its file."""
    root = tmp_path_factory.mktemp("on")
    trace_dir = root / "traces"
    trace_dir.mkdir()
    env = {
        "ENVIRONMENT": "perf",
        "PERF_TRACE_DIR": str(trace_dir),
        "PROBE_TRACEPARENT": f"00-{_TRACE_ID}-{_CALLER_SPAN_ID}-01",
    }
    with ThreadPoolExecutor(2) as executor:
        first = executor.submit(run_program, _ON_PROGRAM, root / "first", env)
        second = executor.submit(
            run_program,
            _ON_PROGRAM,
            root / "second",
            {**env, "PROBE_EARLIER_LINE": _EARLIER_LINE},
        )
        run = TracedRun(trace_dir, first.result(), second.result())
    for result in (run.first, run.second):
        assert result["answers"] == [[200, {"item": item}] for item in "abc"]
    return run


def test_each_process_writes_only_its_own_file(traced):
    assert sorted(path.name for path in traced.trace_dir.iterdir()) == sorted(
        f"spans-{result['pid']}.jsonl" for result in (traced.first, traced.second)
    )
    # Three requests each, whatever else the traces hold.
    for result in (traced.first, traced.second):
        spans = [json.loads(line) for line in traced.lines(result) if line != _EARLIER_LINE]
        assert len({span["trace_id"] for span in spans}) == 3


def test_spans_are_appended_to_what_the_file_already_holds(traced):
    lines = traced.lines(traced.second)

    assert lines[0] == _EARLIER_LINE
    assert len(lines) > 1


def test_a_record_has_exactly_the_agreed_keys_and_types(traced):
    records = traced.records()

    assert records
    for record in records:
        assert set(record) == RECORD_KEYS
        assert re.fullmatch(r"[0-9a-f]{32}", record["trace_id"])
        assert re.fullmatch(r"[0-9a-f]{16}", record["span_id"])
        assert record["parent_id"] is None or re.fullmatch(r"[0-9a-f]{16}", record["parent_id"])
        assert record["clock"] == "backend"
        assert type(record["start_ns"]) is int
        assert type(record["end_ns"]) is int
        assert 0 < record["start_ns"] <= record["end_ns"]
        assert record["status"] == "ok", "every probe request succeeded"
        assert isinstance(record["attributes"], dict)
    assert len({record["span_id"] for record in records}) == len(records)


def test_a_request_records_fastapis_own_steps_under_the_server_span(traced):
    spans = trace_of(traced.records(), _TRACE_ID)
    server = server_span(spans)

    assert server["name"] == "GET /probe/items/{item_id}"
    children = {span["name"] for span in spans if span["parent_id"] == server["span_id"]}
    assert {"fastapi.dependencies", "fastapi.endpoint", "fastapi.serialization"} <= children


def test_the_traceparent_header_gives_the_trace_id_and_the_server_spans_parent(traced):
    server = server_span(trace_of(traced.records(), _TRACE_ID))

    assert server["parent_id"] == _CALLER_SPAN_ID


def test_a_request_without_traceparent_starts_a_new_trace(traced):
    own_traces = {record["trace_id"] for record in traced.records()} - {_TRACE_ID}

    assert len(own_traces) == 2, "two requests without the header, two new trace ids"
    for trace_id in own_traces:
        assert server_span(trace_of(traced.records(), trace_id))["parent_id"] is None


def test_the_global_tracer_provider_stays_unconfigured_while_tracing(traced):
    assert traced.records(), "tracing must be on for this to mean anything"
    assert traced.first["global_provider"] == "opentelemetry.trace.ProxyTracerProvider"


def test_a_working_export_logs_no_warning(traced):
    assert traced.records()
    assert traced.first["warnings"] == []


# ------------------------------------------------------------- a clock that jumps


# Docker Desktop corrects its virtual machine's clock while it runs. The probe
# moves the wall clock back during a request, before anything imports it.
_CLOCK_PROGRAM = """
import time

real_time_ns = time.time_ns
moved_back_ns = 0
time.time_ns = lambda: real_time_ns() - moved_back_ns

from fastapi.testclient import TestClient

from app.main import app

@app.get("/probe/clock")
def move_clock():
    global moved_back_ns
    moved_back_ns = 60_000_000_000
    time.sleep(0.05)
    return {}

client = TestClient(app)
before_ns = real_time_ns()
status = client.get("/probe/clock").status_code
finish(status=status, before_ns=before_ns, after_ns=real_time_ns())
"""


def test_a_wall_clock_that_moves_back_does_not_change_a_spans_times(tmp_path):
    trace_dir = tmp_path / "traces"
    trace_dir.mkdir()

    result = run_program(
        _CLOCK_PROGRAM,
        tmp_path / "work",
        {"ENVIRONMENT": "perf", "PERF_TRACE_DIR": str(trace_dir)},
    )

    assert result["status"] == 200
    records = read_records(trace_dir)
    server = server_span(records)
    # Only for two clocks that were read one after the other.
    tolerance_ns = 5_000_000
    assert server["end_ns"] - server["start_ns"] >= 50_000_000 - tolerance_ns
    for record in records:
        assert result["before_ns"] - tolerance_ns <= record["start_ns"] <= record["end_ns"]
        assert record["end_ns"] <= result["after_ns"] + tolerance_ns


# ---------------------------------------------------------------- failing export


# The suite runs as root in its container, where a read-only directory is still
# writable. A file standing where the directory was refuses writes to anyone.
_FAILING_EXPORT_PROGRAM = """
import shutil
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

trace_dir = Path(os.environ["PERF_TRACE_DIR"])
shutil.rmtree(trace_dir)
if os.environ["PROBE_FAILURE"] == "replaced-by-a-file":
    trace_dir.write_text("not a directory", encoding="utf-8")

client = TestClient(app)
answers = [client.get("/health") for _ in range(3)]
finish(answers=[[a.status_code, a.json()] for a in answers], warnings=warnings)
"""


@pytest.mark.parametrize("failure", ["removed", "replaced-by-a-file"])
def test_a_failing_export_is_logged_once_and_requests_still_succeed(tmp_path, failure):
    trace_dir = tmp_path / "traces"
    trace_dir.mkdir()

    result = run_program(
        _FAILING_EXPORT_PROGRAM,
        tmp_path / "work",
        {
            "ENVIRONMENT": "perf",
            "PERF_TRACE_DIR": str(trace_dir),
            "PROBE_FAILURE": failure,
        },
    )

    assert result["answers"] == [[200, {"status": "ok"}]] * 3
    assert len(result["warnings"]) == 1, result["warnings"]

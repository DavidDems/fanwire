"""No user data reaches a span file (PERF-002, ADR 0061 item 3).

One program (see test_perf_tracing.py for how these run) sends requests that
carry a different marker in each place user data can be. The markers are then
looked for in the raw bytes of everything it wrote, not in parsed fields.
"""

from __future__ import annotations

import importlib
import json
from typing import Any

import pytest

from tests.test_perf_tracing import read_records, run_program, server_span, trace_of

_ALLOWED = frozenset(
    {
        "http.request.method",
        "http.route",
        "http.response.status_code",
        "code.function.name",
        "error.type",
        "db.query.text",
        "db.query.fingerprint",
        "db.response.rows",
    }
)

# Letters and digits only, lower case: URL encoding, JSON escaping and host
# name normalisation all leave a marker as it is.
_MARKERS = {
    place: f"zq{index:02d}{place.replace('-', '')}qz"
    for index, place in enumerate(
        [
            "authorization",
            "cookie",
            "host",
            "user-agent",
            "baggage",
            "tracestate",
            "path",
            "query",
            "body",
            "statement-parameter",
            "statement-literal",
            "failing-parameter",
            "exception-message",
            "http-error-detail",
            "invalid-body",
            "unknown-path",
            "method",
            "span-attribute",
            "span-event",
            "span-exception",
            "span-status",
            "database-user",
            "database-password",
            "database-name",
        ]
    )
}

# Each request and the status it must answer with, tracing or not.
_STATUSES = {
    "everything": 200,
    "failing-statement": 503,
    "unhandled": 500,
    "http-error": 409,
    "invalid-body": 422,
    "unknown-path": 404,
    "unknown-method": 405,
    "own-span-data": 200,
    "database-down": 503,
}
_TRACE_IDS = {name: f"{index:032x}" for index, name in enumerate(_STATUSES, start=1)}

_PROGRAM = """
from fastapi import Depends, HTTPException
from fastapi.testclient import TestClient
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode
from pydantic import BaseModel
from sqlalchemy import text

from app.dependencies import _get_session_factory, get_session, get_settings
from app.main import app

probe = json.loads(os.environ["PROBE_INPUT"])
marks = probe["markers"]

class Item(BaseModel):
    note: str
    size: int

@app.post("/probe/items/{item_id}")
def write_item(item_id: str, q: str, item: Item, session=Depends(get_session)):
    session.execute(text("select cast(:v as text)"), {"v": marks["statement-parameter"]})
    session.execute(text(f"select '{marks['statement-literal']}' as note"))
    return {"item": item_id, "q": q, "note": item.note}

# PostgreSQL's error quotes the value: invalid input syntax for type integer.
@app.get("/probe/failing-statement")
def failing_statement(session=Depends(get_session)):
    session.execute(text("select cast(cast(:v as text) as integer)"), {"v": marks["failing-parameter"]})

@app.get("/probe/unhandled")
def unhandled():
    raise RuntimeError(marks["exception-message"])

@app.get("/probe/http-error")
def http_error():
    raise HTTPException(409, detail=marks["http-error-detail"])

@app.get("/probe/own-span-data")
def own_span_data():
    span = trace.get_current_span()
    span.set_attribute("enduser.id", marks["span-attribute"])
    span.add_event("note", {"value": marks["span-event"]})
    span.record_exception(ValueError(marks["span-exception"]))
    span.set_status(Status(StatusCode.ERROR, marks["span-status"]))
    return "done"

@app.get("/probe/read")
def read(session=Depends(get_session)):
    session.execute(text("select 1"))

statuses = {}
client = TestClient(app, raise_server_exceptions=False)

def send(name, method, path, headers=None, **kwargs):
    traceparent = f"00-{probe['trace_ids'][name]}-00f067aa0ba902b7-01"
    response = client.request(
        method, path, headers={"traceparent": traceparent, **(headers or {})}, **kwargs
    )
    statuses[name] = response.status_code
    return response

everything = send(
    "everything",
    "POST",
    f"/probe/items/{marks['path']}?q={marks['query']}",
    headers={
        "Authorization": f"Bearer {marks['authorization']}",
        "Cookie": f"session={marks['cookie']}",
        "Host": f"{marks['host']}.example",
        "User-Agent": marks["user-agent"],
        "baggage": f"user={marks['baggage']}",
        "tracestate": f"vendor={marks['tracestate']}",
    },
    json={"note": marks["body"], "size": 1},
)
send("failing-statement", "GET", "/probe/failing-statement")
send("unhandled", "GET", "/probe/unhandled")
send("http-error", "GET", "/probe/http-error")
send(
    "invalid-body",
    "POST",
    "/probe/items/1?q=a",
    json={"note": "n", "size": marks["invalid-body"]},
)
send("unknown-path", "GET", f"/{marks['unknown-path']}")
send("unknown-method", marks["method"].upper(), "/health")
send("own-span-data", "GET", "/probe/own-span-data")

_get_session_factory().kw["bind"].dispose()
os.environ["DATABASE_URL"] = (
    f"postgresql+psycopg://{marks['database-user']}:{marks['database-password']}"
    f"@127.0.0.1:1/{marks['database-name']}"
)
get_settings.cache_clear()
_get_session_factory.cache_clear()
send("database-down", "GET", "/probe/read")

finish(statuses=statuses, everything=everything.json())
"""


class RedactionRun:
    def __init__(self, written: bytes, records: list[dict[str, Any]]) -> None:
        self.written = written
        self.records = records

    def trace(self, name: str) -> list[dict[str, Any]]:
        return trace_of(self.records, _TRACE_IDS[name])

    def named(self, trace_name: str, span_name: str) -> list[dict[str, Any]]:
        return [span for span in self.trace(trace_name) if span["name"] == span_name]


@pytest.fixture(scope="module")
def redaction_run(postgres_url, tmp_path_factory):
    root = tmp_path_factory.mktemp("redaction")
    trace_dir = root / "traces"
    trace_dir.mkdir()
    result = run_program(
        _PROGRAM,
        root / "work",
        {
            "ENVIRONMENT": "perf",
            "PERF_TRACE_DIR": str(trace_dir),
            "DATABASE_URL": postgres_url,
            "PROBE_INPUT": json.dumps({"markers": _MARKERS, "trace_ids": _TRACE_IDS}),
        },
    )
    # The markers really travelled, tracing or not.
    assert result["statuses"] == _STATUSES
    assert result["everything"] == {
        "item": _MARKERS["path"],
        "q": _MARKERS["query"],
        "note": _MARKERS["body"],
    }
    # Names as well as contents: a file name can leak too.
    files = sorted(path for path in trace_dir.rglob("*") if path.is_file())
    written = b"\n".join(path.name.encode() + b"\n" + path.read_bytes() for path in files)
    return RedactionRun(written, read_records(trace_dir))


@pytest.mark.parametrize("place", _MARKERS)
def test_a_planted_marker_is_in_no_byte_of_the_span_files(redaction_run, place):
    # Every request left its server span, so there was something to leak into.
    recorded = {record["trace_id"] for record in redaction_run.records}
    assert set(_TRACE_IDS.values()) <= recorded

    assert _MARKERS[place].encode() not in redaction_run.written.lower()


def test_the_statements_that_carried_markers_were_recorded(redaction_run):
    queries = redaction_run.named("everything", "db.query")
    failed = redaction_run.named("failing-statement", "db.query")

    assert len(queries) == 2
    assert queries[1]["attributes"]["db.query.text"] == "select ? as note"
    assert [span["status"] for span in failed] == ["error"]


def test_the_allowlist_is_exactly_the_agreed_attributes():
    perf_tracing = importlib.import_module("app.perf_tracing")

    assert isinstance(perf_tracing.ALLOWED_ATTRIBUTES, frozenset)
    assert perf_tracing.ALLOWED_ATTRIBUTES == _ALLOWED


def test_no_record_has_an_attribute_outside_the_allowlist(redaction_run):
    written = {key for record in redaction_run.records for key in record["attributes"]}

    # FastAPI and the statements above produce all of these; db.response.rows
    # is allowed but not required.
    assert _ALLOWED - {"db.response.rows"} <= written
    assert written <= _ALLOWED


def test_the_server_span_keeps_the_method_the_route_template_and_the_status(redaction_run):
    server = server_span(redaction_run.trace("everything"))

    assert server["name"] == "POST /probe/items/{item_id}"
    assert server["status"] == "ok"
    assert server["attributes"] == {
        "http.request.method": "POST",
        "http.route": "/probe/items/{item_id}",
        "http.response.status_code": 200,
    }


def test_an_unhandled_exception_is_an_error_known_by_its_type_only(redaction_run):
    server = server_span(redaction_run.trace("unhandled"))

    assert server["status"] == "error"
    assert server["attributes"] == {
        "http.request.method": "GET",
        "http.route": "/probe/unhandled",
        "http.response.status_code": 500,
        "error.type": "RuntimeError",
    }


def test_other_attributes_events_and_the_status_description_are_dropped(redaction_run):
    (endpoint,) = redaction_run.named("own-span-data", "fastapi.endpoint")

    assert endpoint["status"] == "error"
    assert set(endpoint["attributes"]) == {"code.function.name"}

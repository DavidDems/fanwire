"""Database spans of a traced request (PERF-002): `db.connect` and `db.query`.

One program (see test_perf_tracing.py for how these run) drives probe routes
that read a real Postgres through `get_session`, each request under a trace id
chosen here, so a test can pick out its own request's spans.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

import pytest
import sqlalchemy

from tests.test_perf_tracing import read_records, run_program, server_span, trace_of

_PARALLEL = 8

# The first three are plain; the fourth holds a doubled quote; then PostgreSQL's
# other two ways to write a string. Identifiers with digits, quoted or not, are
# in most of them and are not literals.
_LITERALS = {
    "string-and-numbers": (
        "select column_2 from t1 where column_2 = 'abc' and id > 41 and ratio < 3.75",
        "select column_2 from t1 where column_2 = ? and id > ? and ratio < ?",
    ),
    "limit": (
        "select id as label_3 from t1 limit 5",
        "select id as label_3 from t1 limit ?",
    ),
    "quoted-identifier": (
        """select t1.column_2 as "label 4" from t1 where id = 7""",
        """select t1.column_2 as "label 4" from t1 where id = ?""",
    ),
    "doubled-quote": (
        "select id from t1 where column_2 = 'it''s 12 o''clock' and id = 1",
        "select id from t1 where column_2 = ? and id = ?",
    ),
    "escape-string": (
        r"select id from t1 where column_2 = E'it\'s private' and id = 1",
        "select id from t1 where column_2 = ? and id = ?",
    ),
    "dollar-quoted": (
        "select id from t1 where column_2 = $tag$it's private$tag$ and id = 1",
        "select id from t1 where column_2 = ? and id = ?",
    ),
}

_TRACE_NAMES = [
    "cold",
    "warm",
    "no-database",
    "bound-1",
    "bound-2",
    "other-statement",
    "failing",
    "unsampled",
    "in-1",
    "in-3",
    "slow-ping",
    "pool-wait",
    *(f"literal-{case}" for case in _LITERALS),
    *(f"parallel-{n}" for n in range(_PARALLEL)),
]
_TRACE_IDS = {name: f"{index:032x}" for index, name in enumerate(_TRACE_NAMES, start=1)}

_PROGRAM = """
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import bindparam, event, text

from app.dependencies import _get_session_factory, get_session
from app.main import app

probe = json.loads(os.environ["PROBE_INPUT"])
barrier = threading.Barrier(probe["parallel"], timeout=20)
about_to_read = threading.Event()

@app.get("/probe/three")
def three(session=Depends(get_session)):
    session.execute(text("select id from t1"))
    session.execute(text("select column_2 from t1"))
    session.execute(text("select ratio from t1"))
    return "done"

@app.get("/probe/no-database")
def no_database():
    return "done"

@app.get("/probe/bound/{row_id}")
def bound(row_id: int, session=Depends(get_session)):
    session.execute(text("select column_2 from t1 where id = :row_1"), {"row_1": row_id})
    return "done"

@app.get("/probe/other-statement")
def other_statement(session=Depends(get_session)):
    session.execute(text("select ratio from t1 where id = :row_1"), {"row_1": 1})
    return "done"

@app.get("/probe/in/{count}")
def in_list(count: int, session=Depends(get_session)):
    statement = text("select ratio from t1 where id in :ids and column_2 <> :other")
    session.execute(
        statement.bindparams(bindparam("ids", expanding=True)),
        {"ids": list(range(count)), "other": "x"},
    )
    return "done"

@app.get("/probe/literal/{case}")
def literal(case: str, session=Depends(get_session)):
    session.connection().exec_driver_sql(probe["literals"][case])
    return "done"

@app.get("/probe/failing")
def failing(session=Depends(get_session)):
    session.execute(text("select id / 0 from t1"))
    return "done"

@app.get("/probe/wait")
def wait(session=Depends(get_session)):
    about_to_read.set()
    session.execute(text("select id from t1"))
    return "done"

# Every request is inside its route, holding a connection, between its two
# statements at the same moment.
@app.get("/probe/parallel/{n}")
def parallel(n: int, session=Depends(get_session)):
    session.execute(text(f"select id as before_{n} from t1"))
    barrier.wait()
    session.execute(text(f"select id as after_{n} from t1"))
    return "done"

statuses = {}

with TestClient(app) as client:
    def get(trace_name, path, flags="01"):
        traceparent = f"00-{probe['trace_ids'][trace_name]}-00f067aa0ba902b7-{flags}"
        response = client.get(path, headers={"traceparent": traceparent})
        statuses[trace_name] = response.status_code

    get("cold", "/probe/three")
    get("warm", "/probe/three")
    get("no-database", "/probe/no-database")

    engine = _get_session_factory().kw["bind"]
    sent_to_driver = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        sent_to_driver.append(statement)

    event.listen(engine, "before_cursor_execute", capture)
    get("bound-1", "/probe/bound/1")
    get("bound-2", "/probe/bound/2")
    event.remove(engine, "before_cursor_execute", capture)

    get("other-statement", "/probe/other-statement")
    get("failing", "/probe/failing")
    get("unsampled", "/probe/three", flags="00")
    get("in-1", "/probe/in/1")
    get("in-3", "/probe/in/3")
    for case in probe["literals"]:
        get(f"literal-{case}", f"/probe/literal/{case}")

    with ThreadPoolExecutor(probe["parallel"]) as executor:
        list(
            executor.map(
                lambda n: get(f"parallel-{n}", f"/probe/parallel/{n}"),
                range(probe["parallel"]),
            )
        )

    pings = []
    ping = engine.dialect.do_ping

    def slow_ping(dbapi_connection):
        pings.append(True)
        time.sleep(0.3)
        return ping(dbapi_connection)

    engine.dialect.do_ping = slow_ping
    get("slow-ping", "/probe/three")
    engine.dialect.do_ping = ping

    # Take every connection the pool may open, so the request has to wait.
    capacity = engine.pool.size() + engine.pool._max_overflow
    held = [engine.connect() for _ in range(capacity)]
    with ThreadPoolExecutor(1) as executor:
        waiting = executor.submit(get, "pool-wait", "/probe/wait")
        reached = about_to_read.wait(20)
        time.sleep(0.5)
        for connection in held:
            connection.close()
        waiting.result()

finish(statuses=statuses, sent_to_driver=sent_to_driver, pings=len(pings), reached=reached)
"""


class DatabaseRun:
    def __init__(self, result: dict[str, Any], records: list[dict[str, Any]]) -> None:
        self.sent_to_driver: list[str] = result["sent_to_driver"]
        self.records = records

    def trace(self, name: str) -> list[dict[str, Any]]:
        return trace_of(self.records, _TRACE_IDS[name])

    def named(self, trace_name: str, span_name: str) -> list[dict[str, Any]]:
        return [span for span in self.trace(trace_name) if span["name"] == span_name]

    def query_texts(self, trace_name: str) -> list[str]:
        return [span["attributes"]["db.query.text"] for span in self.named(trace_name, "db.query")]

    def only_query(self, trace_name: str) -> dict[str, Any]:
        queries = self.named(trace_name, "db.query")
        assert len(queries) == 1, queries
        return queries[0]


@pytest.fixture(scope="module")
def database_run(postgres_url, tmp_path_factory):
    engine = sqlalchemy.create_engine(postgres_url)
    with engine.begin() as connection:
        connection.execute(
            sqlalchemy.text("create table t1 (id integer, column_2 text, ratio numeric)")
        )
        connection.execute(sqlalchemy.text("insert into t1 values (1, 'one', 1.5), (2, 'two', 2)"))
    engine.dispose()

    root = tmp_path_factory.mktemp("database")
    trace_dir = root / "traces"
    trace_dir.mkdir()
    result = run_program(
        _PROGRAM,
        root / "work",
        {
            "ENVIRONMENT": "perf",
            "PERF_TRACE_DIR": str(trace_dir),
            "DATABASE_URL": postgres_url,
            "PROBE_INPUT": json.dumps(
                {
                    "parallel": _PARALLEL,
                    "literals": {case: sql for case, (sql, _) in _LITERALS.items()},
                    "trace_ids": _TRACE_IDS,
                }
            ),
        },
    )
    # The probes themselves worked, tracing or not.
    expected = dict.fromkeys(_TRACE_NAMES, 200) | {"failing": 503}
    assert result["statuses"] == expected
    assert result["pings"] == 1
    assert result["reached"]
    assert len(result["sent_to_driver"]) == 2
    return DatabaseRun(result, read_records(trace_dir))


# "cold" is the process's first use of the database: SQLAlchemy asks the server
# for its version and settings while connecting, and the route ran none of that.
@pytest.mark.parametrize("trace_name", ["cold", "warm"])
def test_a_route_running_three_statements_records_three_queries(database_run, trace_name):
    assert database_run.query_texts(trace_name) == [
        "select id from t1",
        "select column_2 from t1",
        "select ratio from t1",
    ]


@pytest.mark.parametrize("trace_name", ["cold", "warm"])
def test_a_route_reading_the_database_records_one_connect_before_its_queries(
    database_run, trace_name
):
    connects = database_run.named(trace_name, "db.connect")

    assert len(connects) == 1
    assert connects[0]["end_ns"] <= database_run.named(trace_name, "db.query")[0]["start_ns"]


@pytest.mark.parametrize("trace_name", ["cold", "warm"])
def test_database_spans_are_inside_their_requests_server_span(database_run, trace_name):
    spans = database_run.trace(trace_name)
    server = server_span(spans)
    parents = {span["span_id"]: span["parent_id"] for span in spans}
    database_spans = [span for span in spans if span["name"].startswith("db.")]

    assert database_spans
    for span in database_spans:
        ancestor = span["parent_id"]
        while ancestor != server["span_id"]:
            assert ancestor in parents, f"{span['name']} does not lead to the server span"
            ancestor = parents[ancestor]
        assert server["start_ns"] <= span["start_ns"]
        assert span["end_ns"] <= server["end_ns"]


def test_a_route_that_reads_nothing_records_no_database_span(database_run):
    names = {span["name"] for span in database_run.trace("no-database")}

    assert not {name for name in names if name.startswith("db.")}


def test_the_connect_span_covers_the_wait_for_a_pooled_connection(database_run):
    # Every connection was held for 0.5 s after the route was reached.
    (connect,) = database_run.named("pool-wait", "db.connect")

    assert connect["end_ns"] - connect["start_ns"] >= 300_000_000
    assert connect["end_ns"] <= database_run.only_query("pool-wait")["start_ns"]


def test_the_connect_span_covers_the_pre_ping(database_run):
    # The pool's ping was slowed by 0.3 s.
    (connect,) = database_run.named("slow-ping", "db.connect")

    assert connect["end_ns"] - connect["start_ns"] >= 250_000_000


def test_the_pre_ping_is_not_counted_as_a_statement(database_run):
    assert len(database_run.named("slow-ping", "db.query")) == 3


def test_concurrent_requests_keep_their_database_spans_apart(database_run):
    for n in range(_PARALLEL):
        spans = database_run.trace(f"parallel-{n}")
        own_ids = {span["span_id"] for span in spans}
        server = server_span(spans)

        assert database_run.query_texts(f"parallel-{n}") == [
            f"select id as before_{n} from t1",
            f"select id as after_{n} from t1",
        ]
        assert len(database_run.named(f"parallel-{n}", "db.connect")) == 1
        for span in spans:
            assert span is server or span["parent_id"] in own_ids


@pytest.mark.parametrize("case", _LITERALS)
def test_every_literal_in_a_statement_becomes_a_question_mark(database_run, case):
    _, expected = _LITERALS[case]

    assert database_run.query_texts(f"literal-{case}") == [expected]


def test_a_statement_without_literals_is_recorded_as_sent(database_run):
    # The driver's placeholder names the parameter (row_1), which has a digit.
    assert "row_1" in database_run.sent_to_driver[0]
    assert database_run.query_texts("bound-1") == [database_run.sent_to_driver[0]]


def test_the_fingerprint_is_the_start_of_the_texts_sha256(database_run):
    queries = [span for span in database_run.records if span["name"] == "db.query"]

    assert queries
    for query in queries:
        text = query["attributes"]["db.query.text"]
        fingerprint = query["attributes"]["db.query.fingerprint"]
        assert re.fullmatch(r"[0-9a-f]{16}", fingerprint)
        assert fingerprint == hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def test_the_same_statement_with_other_parameters_has_the_same_fingerprint(database_run):
    first, second, other = (
        database_run.only_query(name)["attributes"]["db.query.fingerprint"]
        for name in ("bound-1", "bound-2", "other-statement")
    )

    assert first == second
    assert first != other


def test_an_in_list_has_one_fingerprint_whatever_its_length(database_run):
    # SQLAlchemy sends one placeholder per value, so the raw texts differ, and
    # one query would be ranked as many. A single value counts as a list too.
    one, three = (database_run.only_query(name)["attributes"] for name in ("in-1", "in-3"))

    assert one["db.query.text"] == three["db.query.text"]
    assert one["db.query.fingerprint"] == three["db.query.fingerprint"]
    # Only the list is shortened: the rest of the statement is still there.
    assert one["db.query.text"].startswith("select ratio from t1 where id in (")
    assert "column_2 <> %(other)s" in one["db.query.text"]


def test_a_caller_that_did_not_sample_its_trace_is_still_recorded(database_run):
    # The last two characters of traceparent. A local run records everything:
    # a request missing from the evidence would read as a request never made.
    assert len(database_run.query_texts("unsampled")) == 3


def test_a_failing_statement_is_recorded_as_an_error(database_run):
    query = database_run.only_query("failing")

    assert query["status"] == "error"
    assert query["attributes"]["db.query.text"] == "select id / ? from t1"

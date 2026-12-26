"""Request tracing for local performance runs (ADR 0061 items 2 and 3).

On only when ENVIRONMENT is exactly "perf" and PERF_TRACE_DIR names a
directory. Each process then appends every finished span to its own file there.
Everywhere else telemetry_config() switches FastAPI's telemetry off and
trace_engine() returns without touching the engine.

The OpenTelemetry SDK is a dev dependency the Lambda image does not carry, so
only _tracer_provider(), on the switched-on path, may import it.

app.main needs this before Settings exists, so the module reads its two
variables from the environment itself, as app.cold_start does.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from typing import TYPE_CHECKING, Any

from aws_lambda_powertools import Logger
from fastapi.telemetry import TelemetryConfig
from opentelemetry.trace import Span, StatusCode, Tracer, TracerProvider
from sqlalchemy import Engine, event
from sqlalchemy.pool import PoolProxiedConnection, QueuePool

if TYPE_CHECKING:
    from opentelemetry.sdk.trace import ReadableSpan

logger = Logger()

# The only attributes that are ever written. FastAPI also records the raw path
# and query string, which hold user data.
ALLOWED_ATTRIBUTES = frozenset(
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


def telemetry_config() -> TelemetryConfig:
    """FastAPI's `telemetry` argument: every signal off, or tracing alone on."""
    trace_dir = _trace_dir()
    if trace_dir is None:
        return {"tracing": False, "metrics": False, "logs": False}
    return {
        "tracing": True,
        "tracer_provider": _tracer_provider(trace_dir),
        "metrics": False,
        "logs": False,
        # FastAPI could otherwise add an OTLP exporter from the environment,
        # which would send spans out without the allowlist.
        "auto_configure": False,
    }


def trace_engine(engine: Engine) -> None:
    """Records the engine's connection checkouts and statements when tracing is on."""
    trace_dir = _trace_dir()
    if trace_dir is None:
        return
    tracer = _tracer_provider(trace_dir).get_tracer(__name__)
    _trace_checkouts(engine, tracer)
    _trace_statements(engine, tracer)


def _trace_dir() -> str | None:
    trace_dir = os.environ.get("PERF_TRACE_DIR")
    if not trace_dir:
        return None
    if os.environ.get("ENVIRONMENT") != "perf":
        raise RuntimeError(
            "PERF_TRACE_DIR is set but ENVIRONMENT is not exactly 'perf': "
            "requests are traced only in a local performance run"
        )
    return trace_dir


# ------------------------------------------------------------------ span files


@lru_cache(maxsize=1)
def _tracer_provider(trace_dir: str) -> TracerProvider:
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider as SdkTracerProvider
    from opentelemetry.sdk.trace.export import (
        SimpleSpanProcessor,
        SpanExporter,
        SpanExportResult,
    )
    from opentelemetry.sdk.trace.sampling import ALWAYS_ON

    span_file = _SpanFile(trace_dir)

    class FileExporter(SpanExporter):
        def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
            written = [span_file.write(span) for span in spans]
            return SpanExportResult.SUCCESS if all(written) else SpanExportResult.FAILURE

    # Always on: the SDK's default follows the caller's sampling flag and the
    # OTEL_TRACES_SAMPLER variable, and a request missing from the evidence
    # would read as one never made.
    provider = SdkTracerProvider(
        sampler=ALWAYS_ON, resource=Resource.get_empty(), shutdown_on_exit=False
    )
    # Not the batching processor: a run may end by killing the process.
    provider.add_span_processor(SimpleSpanProcessor(FileExporter()))
    return provider


class _SpanFile:
    """This process's span file. A failed write never raises."""

    def __init__(self, trace_dir: str) -> None:
        self._trace_dir = trace_dir
        self._lock = threading.Lock()
        self._pid: int | None = None
        self._descriptor = -1
        self._failure_logged = False

    def write(self, span: ReadableSpan) -> bool:
        try:
            line = json.dumps(_record(span)).encode() + b"\n"
            with self._lock:
                if os.write(self._open(), line) != len(line):
                    raise OSError("the span was written in part")
        except Exception as exc:  # noqa: BLE001  # tracing never fails a request
            self._log_failure(exc)
            return False
        return True

    def _open(self) -> int:
        # Keyed by pid, so a forked child does not write to its parent's file.
        pid = os.getpid()
        if self._pid != pid:
            path = os.path.join(self._trace_dir, f"spans-{pid}.jsonl")
            self._descriptor = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
            self._pid = pid
        return self._descriptor

    def _log_failure(self, exc: Exception) -> None:
        with self._lock:
            if self._failure_logged:
                return
            self._failure_logged = True
        # The type only: a message can quote what was being written.
        logger.warning(
            "perf trace export failed; later failures are not logged",
            extra={"exception_type": type(exc).__name__},
        )


def _record(span: ReadableSpan) -> dict[str, Any]:
    """What is written of a span. Its events and status description are not.

    The name is safe to write: FastAPI builds it from a known method and the
    route template, never the path, and the names used here are constants.
    """
    context = span.get_span_context()
    if context is None:
        raise ValueError("a finished span has no context")
    attributes: Mapping[str, Any] = span.attributes or {}
    return {
        "trace_id": f"{context.trace_id:032x}",
        "span_id": f"{context.span_id:016x}",
        "parent_id": f"{span.parent.span_id:016x}" if span.parent else None,
        "name": span.name,
        "clock": "backend",
        "start_ns": span.start_time,
        "end_ns": span.end_time,
        "status": "error" if span.status.status_code is StatusCode.ERROR else "ok",
        "attributes": {k: v for k, v in attributes.items() if k in ALLOWED_ATTRIBUTES},
    }


# -------------------------------------------------------------- database spans


# Set while a connection is checked out: on the engine's first connection
# SQLAlchemy runs statements of its own, which belong to db.connect.
_connecting: ContextVar[bool] = ContextVar("perf_tracing_connecting", default=False)


@contextmanager
def _span(
    tracer: Tracer, name: str, attributes: Mapping[str, str] | None = None
) -> Iterator[Span]:
    span = tracer.start_span(name, attributes=attributes)
    try:
        yield span
    except BaseException as exc:
        error = type(exc)
        span.set_attribute("error.type", f"{error.__module__}.{error.__qualname__}")
        span.set_status(StatusCode.ERROR)
        raise
    finally:
        span.end()


def _trace_checkouts(engine: Engine, tracer: Tracer) -> None:
    class TracedQueuePool(QueuePool):
        def connect(self) -> PoolProxiedConnection:
            token = _connecting.set(True)
            try:
                with _span(tracer, "db.connect"):
                    return super().connect()
            finally:
                _connecting.reset(token)

    # SQLAlchemy has no event before a checkout, so connect() itself is timed.
    # Changing the class keeps the pool's configuration and listeners, and
    # Engine.dispose() builds the next pool from the same class.
    if type(engine.pool) is not QueuePool:
        raise TypeError(f"cannot trace a {type(engine.pool).__name__}")
    engine.pool.__class__ = TracedQueuePool


def _trace_statements(engine: Engine, tracer: Tracer) -> None:
    """Runs each driver call inside its span.

    The do_execute events let a listener make the call itself. One `with` then
    ends the span on every path, and no span is kept between two events, where
    a nested or concurrent execution could take the wrong one.
    """
    dialect = engine.dialect

    def run(cursor: Any, statement: str, call: Callable[[], None]) -> bool:
        if _connecting.get():
            return False  # SQLAlchemy makes the call as usual
        text, fingerprint = _describe(statement)
        attributes = {"db.query.text": text, "db.query.fingerprint": fingerprint}
        with _span(tracer, "db.query", attributes) as span:
            call()
            if cursor.rowcount >= 0:
                span.set_attribute("db.response.rows", cursor.rowcount)
        return True

    def do_execute(cursor: Any, statement: str, parameters: Any, context: Any) -> bool:
        return run(
            cursor, statement, lambda: dialect.do_execute(cursor, statement, parameters, context)
        )

    def do_executemany(cursor: Any, statement: str, parameters: Any, context: Any) -> bool:
        return run(
            cursor,
            statement,
            lambda: dialect.do_executemany(cursor, statement, parameters, context),
        )

    def do_execute_no_params(cursor: Any, statement: str, context: Any) -> bool:
        return run(
            cursor, statement, lambda: dialect.do_execute_no_params(cursor, statement, context)
        )

    event.listen(engine, "do_execute", do_execute)
    event.listen(engine, "do_executemany", do_executemany)
    event.listen(engine, "do_execute_no_params", do_execute_no_params)


# -------------------------------------------------------------- statement text


# The parts of PostgreSQL's syntax that decide what is a literal. Possessive
# quantifiers (*+, ++) rule out backtracking. An unclosed string runs to the end
# of the statement, so malformed SQL cannot leak its tail.
_TOKEN = re.compile(
    r"""
      (?P<line_comment> --[^\n]*+ )
    | (?P<block_comment> /\* )
    | (?P<literal>
          [eE]'(?:[^'\\]++|\\.|'')*+(?:'|\Z)
        | (?:[nNbBxX]|[uU]&)?'(?:[^']++|'')*+(?:'|\Z)
        | \$(?P<tag>(?:[^\W\d]\w*+)?)\$.*?(?:\$(?P=tag)\$|\Z)
        | 0[xXoObB][0-9a-fA-F_]++
        | (?:\d[\d_]*+(?:\.[\d_]*+)?|\.\d[\d_]*+)(?:[eE][+-]?\d++)?
      )
    | (?P<kept>
          "(?:[^"]++|"")*+"     # quoted identifier
        | [^\W\d][\w$]*+        # identifier or keyword, digits included
        | \$\d++                # numbered placeholder
      )
    """,
    re.VERBOSE | re.DOTALL,
)

_COMMENT_MARK = re.compile(r"/\*|\*/")

# An IN list of placeholders, casts included. Quoted identifiers are matched
# only to step over them.
_ITEM = r"(?:%\(\w++\)s|%s|\$\d++|\?)(?:::\w++(?:[ ]\w++)*+(?:\([?,\s]*+\))?+(?:\[\])*+)?+"
_IN_LIST = re.compile(
    rf'"(?:[^"]++|"")*+"|\b(?P<start>IN\s*+\()\s*+{_ITEM}(?:\s*+,\s*+{_ITEM})*+\s*+\)',
    re.IGNORECASE,
)


@lru_cache(maxsize=1024)
def _describe(statement: str) -> tuple[str, str]:
    """The statement's text without its data, and that text's fingerprint."""
    text = _IN_LIST.sub(
        lambda match: f"{match['start']}...)" if match["start"] else match[0],
        _without_literals(statement),
    )
    return text, hashlib.sha256(text.encode()).hexdigest()[:16]


def _without_literals(statement: str) -> str:
    parts: list[str] = []
    position = 0
    while token := _TOKEN.search(statement, position):
        parts.append(statement[position : token.start()])
        position = token.end()
        if token["kept"] is not None:
            parts.append(token["kept"])
        elif token["literal"] is not None:
            parts.append("?")
        else:
            # A space, because a comment separates the words around it.
            parts.append(" ")
            if token["block_comment"]:
                position = _block_comment_end(statement, position)
    parts.append(statement[position:])
    return "".join(parts)


def _block_comment_end(statement: str, position: int) -> int:
    """Where the comment opened before `position` closes; PostgreSQL's nest."""
    depth = 1
    while depth:
        mark = _COMMENT_MARK.search(statement, position)
        if mark is None:
            return len(statement)
        depth += 1 if mark[0] == "/*" else -1
        position = mark.end()
    return position

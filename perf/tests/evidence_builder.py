"""Builds run directories (run.json and spans.jsonl) and calls the PERF-005 command lines.

One iteration is one trace: a root on the runner's clock, one request span after the other below
it, and the backend's spans below each request on their own clock. All times are whole
milliseconds, so expected values can be worked out by hand.
"""

import contextlib
import copy
import importlib
import io
import json
import re
from pathlib import Path
from typing import NamedTuple

from span_builder import span, write_spans

ROOT = Path(__file__).resolve().parents[2]
BACKEND_EPOCH_MS = 1_766_700_000_000
FEED = "home-feed"
GAME = "game-page"
POSTS_FP = "0a" * 8
LIKES_FP = "1b" * 8
OTHER_FP = "2c" * 8

META = {
    "commit": "c0ffee1234567890c0ffee1234567890c0ffee12",
    "dirty": False,
    "started_at": "2026-12-26T10:11:12Z",
    "os": "TestOS 11.22",
    "cpus": 16,
    "memory_bytes": 34359738368,
    "images": {"backend-perf": "sha256:feedbeef"},
    "postgres_version": "17.93",
    "workers": 2,
    "seed_counts": {"posts": 20500, "users": 300},
    "instrumentation_version": "instr-7",
    "unavailable": {},
}


def ms(value):
    return value * 1_000_000


def request(route="/feed", queries=(), **overrides):
    """A request to put in an iteration. `queries` holds (fingerprint, duration in ms) pairs."""
    spec = {
        "method": "GET",
        "route": route,
        "queries": list(queries),
        "network": 20,
        "handler": 8,
        "measured": True,
        "response_bytes": 500,
        "traced": True,  # False: the backend wrote no span for it
        "attributes": {},  # added to the runner's request span
        "query_attributes": {},  # added to every db.query span
        "name": "request",
    }
    assert overrides.keys() <= spec.keys()
    return spec | overrides


def backend_ms(spec):
    """Dependencies 10 (4 of them the connection), handler, statements, serialization 8, own 2."""
    return 20 + spec["handler"] + sum(duration for _, duration in spec["queries"])


def iteration(
    trace, *requests, scenario=FEED, number=0, completed=True, lead=10, tail=10, page=None
):
    """(span records, sample). The root lasts lead + every request + tail."""
    records, listed, now = [], [], lead
    for index, spec in enumerate(requests):
        request_id = f"{trace}-r{index}"
        duration = spec["network"] + backend_ms(spec)
        records.append(
            span(
                request_id,
                ms(now),
                ms(now + duration),
                f"{trace}-root",
                trace=trace,
                clock="runner",
                attributes=spec["attributes"],
            )
            | {"name": spec["name"]}
        )
        if spec["traced"]:
            records.extend(_backend_spans(trace, request_id, spec))
        listed.append(
            {
                "trace_id": trace,
                "span_id": request_id,
                "method": spec["method"],
                "route": spec["route"],
                "status": 200,
                "duration_ms": duration,
                "response_bytes": spec["response_bytes"],
                "measured": spec["measured"],
            }
        )
        now += duration
    total = now + tail
    root = span(f"{trace}-root", 0, ms(total), trace=trace, clock="runner")
    sample = {
        "scenario": scenario,
        "iteration": number,
        "completed": completed,
        "duration_ms": total,
        "trace_id": trace,
        "page": page,
        "requests": listed,
    }
    return [root | {"name": "iteration"}, *records], sample


def _backend_spans(trace, request_id, spec):
    def add(suffix, name, start, end, parent, **attributes):
        record = span(
            f"{request_id}-{suffix}",
            ms(BACKEND_EPOCH_MS + start),
            ms(BACKEND_EPOCH_MS + end),
            parent,
            trace=trace,
            clock="backend",
            attributes=attributes,
        )
        return record | {"name": name}

    server, endpoint = f"{request_id}-server", f"{request_id}-endpoint"
    total = backend_ms(spec)
    http = {
        "http.request.method": spec["method"],
        "http.route": spec["route"],
        "http.response.status_code": 200,
    }
    records = [
        add("server", f"{spec['method']} {spec['route']}", 0, total, request_id, **http),
        add("deps", "fastapi.dependencies", 0, 10, server),
        add("connect", "db.connect", 2, 6, f"{request_id}-deps"),
        add("endpoint", "fastapi.endpoint", 10, total - 10, server),
        add("serialize", "fastapi.serialization", total - 10, total - 2, server),
    ]
    now = 10 + spec["handler"] // 2
    for index, (fingerprint, duration) in enumerate(spec["queries"]):
        attributes = {
            "db.query.text": f"SELECT ? FROM table_{fingerprint}",
            "db.query.fingerprint": fingerprint,
        } | spec["query_attributes"]
        records.append(add(f"q{index}", "db.query", now, now + duration, endpoint, **attributes))
        now += duration
    return records


def page(**overrides):
    return {
        "ttfb_ms": 12.5,
        "fcp_ms": 40.0,
        "lcp_ms": None,
        "cls": 0.01,
        "long_task_ms": 0,
        "js_bytes": 900,
        "total_bytes": 990,
    } | overrides


def scenario(scenario_id=FEED, **overrides):
    return {
        "id": scenario_id,
        "version": 41,
        "sha256": "ab" * 32,
        "kind": "browser",
        "auth": "guest",
        "cache": "warm",
        "network": "none",
        "iterations": 3,
        "warmup": 1,
        "expect_routes": ["/feed"],
    } | overrides


def write_run(directory, iterations, *, scenarios=None, meta=None, statements=(), extra_spans=()):
    """`meta` changes some of META. Returns the directory."""
    directory.mkdir(parents=True)
    records = [record for spans, _ in iterations for record in spans]
    write_spans(directory / "spans.jsonl", [*records, *extra_spans])
    write_json(
        directory / "run.json",
        {
            "schema": 1,
            "meta": copy.deepcopy(META) | (meta or {}),
            "scenarios": [scenario()] if scenarios is None else scenarios,
            "samples": [sample for _, sample in iterations],
            "statements": [
                {"calls": 3, "total_ms": 6.0, "mean_ms": 2.0, "rows": 9, "query": query}
                for query in statements
            ],
        },
    )
    return directory


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def edit_json(path, change):
    """Rewrite the file after `change` has altered its content in place."""
    value = json.loads(path.read_text(encoding="utf-8"))
    change(value)
    write_json(path, value)


def budget(metric, maximum, level="hard", route=None):
    entry = {"metric": metric, "max": maximum, "level": level}
    return entry if route is None else entry | {"route": route}


def budgets(**by_scenario):
    """`home_feed=...` stands for the id `home-feed`. Each value changes some of the defaults."""
    defaults = {"weight": 1, "expect_spans": {}, "budgets": []}
    return {
        "schema": 1,
        "scenarios": {
            key.replace("_", "-"): defaults | entry for key, entry in by_scenario.items()
        },
    }


class Result(NamedTuple):
    code: int
    text: str  # stdout and stderr


def call(module, *arguments):
    """`python -m perf.<module> <arguments>`, in this process."""
    # Imported here, so that a missing module fails each test instead of the collection.
    main = importlib.import_module(f"perf.{module}").main
    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        try:
            code = main([str(argument) for argument in arguments])
        except SystemExit as stop:  # argparse
            code = stop.code
    return Result(code or 0, output.getvalue())


def has_number(text, number):
    """Whether the number stands alone in the text, as 120, 120.0 or 120.00."""
    return re.search(rf"(?<![\d.]){number}(?:\.0+)?(?![\d]|\.\d)", text) is not None


def lines_with(text, *parts):
    """The lines that hold every part; an int must stand alone as a number."""
    return [
        line
        for line in text.splitlines()
        if all(has_number(line, p) if isinstance(p, int) else p in line for p in parts)
    ]

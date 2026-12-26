"""Loads a run directory: run.json (what was run) joined with spans.jsonl (where the time went)."""

import re
from collections import Counter
from dataclasses import MISSING, dataclass, fields
from pathlib import Path
from typing import Any, get_type_hints

from perf.analysis.files import InputError, read_json, require_keys
from perf.analysis.traces import Trace, TraceError, load

Number = int | float

META_KEYS = (
    "commit",
    "dirty",
    "started_at",
    "os",
    "cpus",
    "memory_bytes",
    "images",
    "postgres_version",
    "workers",
    "seed_counts",
    "instrumentation_version",
    "unavailable",
)
SAMPLE_KEYS = ("scenario", "completed", "duration_ms", "trace_id", "page", "requests")


@dataclass(frozen=True, slots=True)
class Scenario:
    id: str
    version: int
    sha256: str
    kind: str
    auth: str
    cache: str
    network: str
    iterations: int


@dataclass(frozen=True, slots=True)
class Request:
    span_id: str
    method: str
    route: str
    duration_ms: Number | None
    response_bytes: int | None
    measured: bool


@dataclass(frozen=True, slots=True)
class Page:
    ttfb_ms: Number | None
    fcp_ms: Number | None
    lcp_ms: Number | None
    cls: Number | None
    long_task_ms: Number | None
    js_bytes: int | None
    total_bytes: int | None


@dataclass(frozen=True, slots=True)
class Statement:
    """One row of pg_stat_statements."""

    query: str
    calls: int
    total_ms: Number
    mean_ms: Number
    rows: int
    scenario: str | None = None


@dataclass(frozen=True, slots=True)
class Sample:
    """One completed iteration."""

    scenario: str
    duration_ms: Number
    page: Page | None
    requests: list[Request]
    trace: Trace

    @property
    def measured_requests(self) -> list[Request]:
        return [request for request in self.requests if request.measured]


@dataclass(frozen=True, slots=True)
class Run:
    meta: dict[str, Any]
    scenarios: dict[str, Scenario]
    attempts: Counter[str]
    samples: list[Sample]
    statements: list[Statement]

    def samples_of(self, scenario_id: str) -> list[Sample]:
        return [sample for sample in self.samples if sample.scenario == scenario_id]


def load_run(directory: Path) -> Run:
    path = directory / "run.json"
    content = read_json(path)
    if content.get("schema") != 1:
        raise InputError(f"{path}: schema is not 1")
    require_keys(content, ("meta", "scenarios", "samples", "statements"), str(path))
    _check_meta(content["meta"])
    listed = _items(content, "scenarios")
    scenarios = {
        scenario.id: scenario
        for scenario in (_build(Scenario, raw, f"scenario {n}") for n, raw in enumerate(listed, 1))
    }
    _check_scenarios(scenarios, len(listed))

    samples = _items(content, "samples")
    for number, raw in enumerate(samples, 1):
        require_keys(raw, SAMPLE_KEYS, f"sample {number}")
        if raw["scenario"] not in scenarios:
            raise InputError(f"sample {number} belongs to a scenario that run.json does not list")
    statements = [
        _build(Statement, raw, f"statement {number}")
        for number, raw in enumerate(_items(content, "statements"), 1)
    ]
    if any(s.scenario is not None and s.scenario not in scenarios for s in statements):
        raise InputError("a statement belongs to a scenario that run.json does not list")
    traces = _load_traces(directory / "spans.jsonl")
    return Run(
        meta=content["meta"],
        scenarios=scenarios,
        attempts=Counter(raw["scenario"] for raw in samples),
        samples=[
            _sample(raw, traces, f"sample {number}")
            for number, raw in enumerate(samples, 1)
            if raw["completed"] is True
        ],
        statements=statements,
    )


def _check_meta(meta: Any) -> None:
    require_keys(meta, META_KEYS, "meta in run.json")
    unavailable = meta["unavailable"]
    if not isinstance(unavailable, dict):
        raise InputError("unavailable in run.json is not an object")
    for key in META_KEYS:
        if meta[key] is None and not unavailable.get(key):
            raise InputError(f"meta in run.json has no value for {key} and no reason for that")
    for key in ("images", "seed_counts"):
        if not isinstance(meta[key], dict | None):
            raise InputError(f"{key} in run.json is not an object")


def _check_scenarios(scenarios: dict[str, Scenario], listed: int) -> None:
    if len(scenarios) != listed:
        raise InputError("run.json lists a scenario id twice")
    for scenario in scenarios.values():
        # The id becomes part of a file name.
        if not re.fullmatch(r"[\w-]+", scenario.id):
            raise InputError("a scenario id in run.json is not made of letters, digits, _ and -")
        if scenario.kind not in ("api", "browser"):
            raise InputError(f"scenario {scenario.id}: kind is neither api nor browser")


def _load_traces(path: Path) -> dict[str, Trace]:
    try:
        return {trace.trace_id: trace for trace in load([path])}
    except OSError as error:
        raise InputError(f"cannot read {path}: {error.strerror}") from error
    except TraceError as error:
        raise InputError(str(error)) from error


def _sample(raw: dict[str, Any], traces: dict[str, Trace], where: str) -> Sample:
    trace = traces.get(raw["trace_id"])
    if trace is None:
        raise InputError(f"{where}: its trace is not in spans.jsonl")
    if not isinstance(raw["duration_ms"], Number):
        raise InputError(f"{where}: duration_ms is not a number")
    sample = Sample(
        scenario=raw["scenario"],
        duration_ms=raw["duration_ms"],
        page=None if raw["page"] is None else _build(Page, raw["page"], f"{where}: page"),
        requests=[_build(Request, item, f"{where}: request") for item in _items(raw, "requests")],
        trace=trace,
    )
    if any(request.span_id not in trace.spans for request in sample.measured_requests):
        raise InputError(f"{where}: the span of a measured request is not in its trace")
    return sample


def _items(content: dict[str, Any], key: str) -> list[Any]:
    items = content[key]
    if not isinstance(items, list):
        raise InputError(f"{key} in run.json is not a list")
    return items


def _build[T](cls: type[T], raw: Any, where: str) -> T:
    """An instance of a dataclass from the keys of the same name. Other keys are ignored."""
    declared = fields(cls)  # type: ignore[arg-type]
    require_keys(raw, [field.name for field in declared if field.default is MISSING], where)
    given = {field.name: raw[field.name] for field in declared if field.name in raw}
    expected = get_type_hints(cls)
    for name, value in given.items():
        if not isinstance(value, expected[name]):
            raise InputError(f"{where}: {name} has the wrong type")
    return cls(**given)

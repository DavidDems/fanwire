"""Ranks what the typical iteration of each scenario spent its time on."""

import hashlib
import json
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, NamedTuple

from perf.analysis.critical_path import critical_path
from perf.analysis.evidence import Number, Request, Run, Sample
from perf.analysis.metrics import fingerprint
from perf.analysis.traces import Span, walk

FORMULA = (
    "score = critical_path_ms * weight. critical_path_ms is the component's time on the critical "
    "path of the scenario's typical trace, which is the completed iteration with the median "
    "duration. weight is the scenario's weight in the budgets file, or 1 if it has none. Equal "
    "scores are ordered by id."
)


class Key(NamedTuple):
    scenario: str
    component: str
    route: str | None
    fingerprint: str | None

    @property
    def id(self) -> str:
        digest = hashlib.sha256(json.dumps(self).encode()).hexdigest()
        return f"{self.scenario}.{self.component}.{digest[:10]}"


@dataclass(frozen=True, slots=True)
class Bottleneck:
    key: Key
    critical_path_ms: float
    score: float
    kind: str
    weight: Number
    trace_id: str

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.key.id,
            **self.key._asdict(),
            "score": {"value": self.score, "kind": self.kind},
            "critical_path_ms": {"value": self.critical_path_ms, "kind": self.kind},
            "weight": self.weight,
            "trace_ids": [self.trace_id],
        }


def rank(
    run: Run, typical: Mapping[str, Sample], weights: Mapping[str, Number]
) -> list[Bottleneck]:
    """The highest score first. `typical` holds one iteration per scenario id."""
    found = [
        bottleneck
        for scenario_id, sample in typical.items()
        for bottleneck in _of_scenario(run, scenario_id, sample, weights.get(scenario_id, 1))
    ]
    return sorted(found, key=lambda bottleneck: (-bottleneck.score, bottleneck.key.id))


def _of_scenario(run: Run, scenario_id: str, sample: Sample, weight: Number) -> list[Bottleneck]:
    root_component = "browser" if run.scenarios[scenario_id].kind == "browser" else "runner"
    keys = {sample.trace.root.span_id: Key(scenario_id, root_component, None, None)}
    for request in sample.measured_requests:
        for _, span in walk(sample.trace.spans[request.span_id]):
            keys[span.span_id] = _key(scenario_id, request, span)

    times: defaultdict[Key, int] = defaultdict(int)
    estimated = set()
    for segment in critical_path(sample.trace):
        # Without a key it belongs to a request made before the measurement.
        if key := keys.get(segment.span_id):
            times[key] += segment.end_ns - segment.start_ns
            if _depends_on_an_estimate(sample.trace.spans[segment.span_id]):
                estimated.add(key)
    return [
        Bottleneck(
            key=key,
            critical_path_ms=time / 1e6,
            score=round(time / 1e6 * weight, 6),
            kind="estimated" if key in estimated else "derived",
            weight=weight,
            trace_id=sample.trace.trace_id,
        )
        for key, time in times.items()
    ]


def _key(scenario_id: str, request: Request, span: Span) -> Key:
    statement = fingerprint(span)
    if span.span_id == request.span_id:
        component, statement = "network", None
    elif statement is not None:
        component = "statement"
    else:
        component = {"db.connect": "connection", "fastapi.endpoint": "handler"}.get(
            span.name, "framework"
        )
    return Key(scenario_id, component, request.route, statement)


def _depends_on_an_estimate(span: Span) -> bool:
    # When requests overlap, the place of the backend's spans decides how much of them, and of
    # the request around them, is on the path.
    return any(part.position == "estimated" for part in (span, *span.children))

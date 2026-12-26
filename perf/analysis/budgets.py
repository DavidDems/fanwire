"""Loads perf/budgets.json. perf/budgets.schema.json describes the same format for editors."""

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from perf.analysis.evidence import Number
from perf.analysis.files import InputError, read_json, require_keys
from perf.analysis.metrics import OF_ITERATION, OF_REQUEST, TIMING

LEVELS = ("hard", "warn", "info")


@dataclass(frozen=True, slots=True)
class Budget:
    metric: str
    route: str | None
    max: Number
    level: str


@dataclass(frozen=True, slots=True)
class ScenarioBudgets:
    weight: Number
    expect_spans: dict[str, list[str]]
    budgets: list[Budget]


def load_budgets(path: Path) -> dict[str, ScenarioBudgets]:
    content = read_json(path)
    _exact_keys(content, {"schema", "scenarios"}, str(path))
    if content["schema"] != 1:
        raise InputError(f"{path}: schema is not 1")
    if not isinstance(content["scenarios"], dict):
        raise InputError(f"{path}: scenarios is not an object")
    return {
        scenario_id: _scenario(raw, f"{path}: {scenario_id}")
        for scenario_id, raw in content["scenarios"].items()
    }


def _scenario(raw: Any, where: str) -> ScenarioBudgets:
    _exact_keys(raw, {"weight", "expect_spans", "budgets"}, where)
    weight, spans, budgets = raw["weight"], raw["expect_spans"], raw["budgets"]
    if not _is_number(weight) or weight <= 0:
        raise InputError(f"{where}: weight is not a number above 0")
    if not isinstance(spans, dict) or not all(_is_texts(names) for names in spans.values()):
        raise InputError(f"{where}: expect_spans does not give a list of span names per route")
    if not isinstance(budgets, list):
        raise InputError(f"{where}: budgets is not a list")
    return ScenarioBudgets(
        weight, spans, [_budget(item, f"{where}: budget {n}") for n, item in enumerate(budgets, 1)]
    )


def _budget(raw: Any, where: str) -> Budget:
    optional = {"route"} if isinstance(raw, dict) and "route" in raw else set()
    _exact_keys(raw, {"metric", "max", "level"} | optional, where)
    budget = Budget(raw["metric"], raw.get("route"), raw["max"], raw["level"])
    if budget.metric not in [*OF_REQUEST, *OF_ITERATION]:
        raise InputError(f"{where}: unknown metric {budget.metric!r}")
    if optional and not isinstance(budget.route, str):
        raise InputError(f"{where}: route is not text")
    if budget.metric not in (OF_REQUEST if optional else OF_ITERATION):
        problem = "takes no route" if optional else "needs a route"
        raise InputError(f"{where}: {budget.metric} {problem}")
    if not _is_number(budget.max) or budget.max < 0:
        raise InputError(f"{where}: max is not a number from 0 up")
    if budget.level not in LEVELS:
        raise InputError(f"{where}: level is not one of {', '.join(LEVELS)}")
    if budget.metric == TIMING and budget.level == "hard":
        raise InputError(f"{where}: {TIMING} cannot be hard, because timings are noisy")
    return budget


def _exact_keys(raw: Any, keys: set[str], where: str) -> None:
    require_keys(raw, keys, where)
    if unknown := sorted(raw.keys() - keys):
        raise InputError(f"{where} has unknown keys: {', '.join(unknown)}")


def _is_number(value: object) -> bool:
    return type(value) in (int, float) and math.isfinite(value)  # type: ignore[arg-type]


def _is_texts(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)

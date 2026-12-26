"""Finds where one version of the scenarios and budgets asks for less than another."""

from pathlib import Path
from typing import Any

from perf.analysis.aggregate import to_json
from perf.analysis.budgets import ScenarioBudgets, load_budgets
from perf.analysis.evidence import Number
from perf.analysis.files import InputError, read_json, require_keys
from perf.analysis.metrics import show

SCENARIO_KEYS = ("id", "iterations", "steps", "complete_when", "expect_routes")
NO_BUDGETS = ScenarioBudgets(weight=1, expect_spans={}, budgets=[])


def weakened(base: Path, head: Path) -> list[str]:
    """One text per case in which the repository `head` is weaker than `base`."""
    base_scenarios, head_scenarios = _load_scenarios(base), _load_scenarios(head)
    base_budgets, head_budgets = _load_budgets(base), _load_budgets(head)
    problems = []
    for scenario_id, scenario in base_scenarios.items():
        if scenario_id in head_scenarios:
            found = _weaker_scenario(scenario, head_scenarios[scenario_id])
        else:
            found = ["the scenario was removed"]
        problems += [f"{scenario_id}: {problem}" for problem in found]
    for scenario_id, entry in base_budgets.items():
        found = _weaker_budgets(entry, head_budgets.get(scenario_id, NO_BUDGETS))
        problems += [f"{scenario_id}: {problem}" for problem in found]
    return problems


def _load_scenarios(repo: Path) -> dict[str, dict[str, Any]]:
    # A mistyped directory would otherwise look like a repository without scenarios.
    if not (repo / "perf").is_dir():
        raise InputError(f"{repo} has no perf directory")
    scenarios = {}
    for path in sorted((repo / "perf" / "scenarios").glob("*.json")):
        scenario = read_json(path)
        require_keys(scenario, SCENARIO_KEYS, str(path))
        if scenario["id"] != path.stem:
            raise InputError(f"{path}: the id is not the file's name")
        if type(scenario["iterations"]) is not int:
            raise InputError(f"{path}: iterations is not a whole number")
        if not isinstance(scenario["expect_routes"], list):
            raise InputError(f"{path}: expect_routes is not a list")
        scenarios[path.stem] = scenario
    return scenarios


def _load_budgets(repo: Path) -> dict[str, ScenarioBudgets]:
    path = repo / "perf" / "budgets.json"
    return load_budgets(path) if path.exists() else {}


def _weaker_scenario(base: dict[str, Any], head: dict[str, Any]) -> list[str]:
    problems = []
    if head["iterations"] < base["iterations"]:
        problems.append(f"iterations went from {base['iterations']} to {head['iterations']}")
    problems += [
        f"{key} changed"
        for key in ("steps", "complete_when")
        # As text, because Python calls 1 and true equal.
        if to_json(base[key]) != to_json(head[key])
    ]
    problems += [
        f"expect_routes no longer lists {route}"
        for route in base["expect_routes"]
        if route not in head["expect_routes"]
    ]
    return problems


def _weaker_budgets(base: ScenarioBudgets, head: ScenarioBudgets) -> list[str]:
    problems = [
        f"expect_spans for {route} no longer lists {name}"
        for route, names in base.expect_spans.items()
        for name in names
        if name not in head.expect_spans.get(route, [])
    ]
    head_limits = _hard_limits(head)
    head_levels = {(budget.metric, budget.route): budget.level for budget in head.budgets}
    for (metric, route), limit in _hard_limits(base).items():
        name = f"the hard budget {metric}" + (f" for {route}" if route else "")
        if (metric, route) in head_limits:
            if (raised := head_limits[metric, route]) > limit:
                problems.append(f"{name} went from {show(limit)} to {show(raised)}")
        elif (metric, route) in head_levels:
            problems.append(f"{name} is now only {head_levels[metric, route]}")
        else:
            problems.append(f"{name} was removed")
    return problems


def _hard_limits(entry: ScenarioBudgets) -> dict[tuple[str, str | None], Number]:
    """The strictest hard limit per metric and route."""
    limits: dict[tuple[str, str | None], Number] = {}
    for budget in entry.budgets:
        if budget.level == "hard":
            key = (budget.metric, budget.route)
            limits[key] = min(budget.max, limits.get(key, budget.max))
    return limits

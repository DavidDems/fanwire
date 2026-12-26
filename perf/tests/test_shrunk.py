"""python -m perf.check --shrunk: a change must not weaken the yardstick unseen (PERF-005)."""

import copy
import json
import subprocess
import sys

import pytest
from evidence_builder import FEED, GAME, ROOT, budget, budgets, call, write_json


def scenario_file(scenario_id):
    return {
        "id": scenario_id,
        "version": 1,
        "title": "Open the page",
        "kind": "browser",
        "auth": "guest",
        "cache": "warm",
        "network": "none",
        "vars": {},
        "steps": [{"goto": "/", "measure": True}, {"click": "#more"}],
        "complete_when": {"selector": ".post", "count": 5},
        "expect_routes": ["/feed", "/users/{id}"],
        "iterations": 10,
        "warmup": 2,
    }


BASE = {
    "scenarios": {FEED: scenario_file(FEED), GAME: scenario_file(GAME)},
    "budgets": budgets(
        home_feed={},
        game_page={
            "expect_spans": {"/feed": ["db.query", "db.connect"], "/users/{id}": ["db.query"]},
            "budgets": [
                budget("statements", 5, route="/feed"),
                budget("js_bytes", 900),
                budget("duration_ms", 200, "warn"),
            ],
        },
    ),
}


def write_repo(directory, repo):
    (directory / "perf").mkdir(parents=True)
    for name, content in repo["scenarios"].items():
        write_json(directory / "perf" / "scenarios" / f"{name}.json", content)
    if repo["budgets"] is not None:
        write_json(directory / "perf" / "budgets.json", repo["budgets"])
    return directory


def shrunk(tmp_path, *changes, base=BASE):
    head = copy.deepcopy(base)
    for change in changes:
        change(head)
    return call(
        "check",
        "--shrunk",
        write_repo(tmp_path / "base", base),
        write_repo(tmp_path / "head", head),
    )


def edit_scenario(**values):
    return lambda repo: repo["scenarios"][GAME].update(values)


def edit_budgets(change):
    return lambda repo: change(repo["budgets"]["scenarios"][GAME])


def edit_statements(**values):
    return edit_budgets(lambda game: game["budgets"][0].update(values))


def remove_scenario(repo):
    del repo["scenarios"][GAME]


def remove_scenario_budgets(repo):
    del repo["budgets"]["scenarios"][GAME]


STEPS = scenario_file(GAME)["steps"]
SHRUNK = {
    "scenario removed": (remove_scenario, []),
    "fewer iterations": (edit_scenario(iterations=9), ["iterations"]),
    "a step dropped": (edit_scenario(steps=STEPS[:1]), ["steps"]),
    "a step changed": (edit_scenario(steps=[STEPS[0], {"click": "#less"}]), ["steps"]),
    "steps reordered": (edit_scenario(steps=STEPS[::-1]), ["steps"]),
    "steps with a new version": (edit_scenario(steps=STEPS[:1], version=2), ["steps"]),
    "complete_when changed": (
        edit_scenario(complete_when={"selector": ".post", "count": 1}),
        ["complete_when"],
    ),
    "expected route dropped": (edit_scenario(expect_routes=["/feed"]), ["/users/{id}"]),
    "expected span dropped": (
        edit_budgets(lambda game: game["expect_spans"].update({"/feed": ["db.query"]})),
        ["/feed", "db.connect"],
    ),
    "expected spans of a route dropped": (
        edit_budgets(lambda game: game["expect_spans"].pop("/users/{id}")),
        ["/users/{id}", "db.query"],
    ),
    "hard budget raised": (edit_statements(max=6), ["statements", "/feed"]),
    "hard budget removed": (
        edit_budgets(lambda game: game["budgets"].pop(0)),
        ["statements", "/feed"],
    ),
    "hard budget without a route removed": (
        edit_budgets(lambda game: game["budgets"].pop(1)),
        ["js_bytes"],
    ),
    "every budget of a scenario removed": (remove_scenario_budgets, ["statements", "js_bytes"]),
    "hard budget now warns": (edit_statements(level="warn"), ["statements", "/feed"]),
    "hard budget now informs": (
        edit_statements(level="info", max=1),
        ["statements", "/feed"],
    ),
}


@pytest.mark.parametrize("case", SHRUNK)
def test_a_weaker_yardstick_fails_and_is_named(tmp_path, case):
    change, named = SHRUNK[case]

    result = shrunk(tmp_path, change)

    assert result.code == 1, result.text
    for text in (GAME, *named):
        assert text in result.text


def test_every_case_is_named_and_not_only_the_first(tmp_path):
    result = shrunk(
        tmp_path,
        lambda repo: repo["scenarios"].pop(FEED),
        edit_scenario(iterations=1, expect_routes=["/feed"]),
        edit_statements(max=50),
        edit_budgets(lambda game: game["budgets"].pop(1)),
    )

    assert result.code == 1
    for text in (FEED, GAME, "iterations", "/users/{id}", "statements", "js_bytes"):
        assert text in result.text


def add_scenario(repo):
    repo["scenarios"]["search"] = scenario_file("search")
    repo["budgets"]["scenarios"]["search"] = {
        "weight": 1,
        "expect_spans": {},
        "budgets": [budget("js_bytes", 5000)],
    }


NOT_SHRUNK = {
    "nothing changed": lambda repo: None,
    "scenario added": add_scenario,
    "title changed": edit_scenario(title="Open the game page"),
    "iterations added": edit_scenario(iterations=11),
    "expected route added": edit_scenario(expect_routes=["/new", "/users/{id}", "/feed"]),
    "expected span added": edit_budgets(
        lambda game: game["expect_spans"].update({"/feed": ["db.connect", "fastapi.x", "db.query"]})
    ),
    "hard budget lowered": edit_statements(max=4),
    "budgets reordered": edit_budgets(lambda game: game["budgets"].reverse()),
    "budget added": edit_budgets(
        lambda game: game["budgets"].append(budget("response_bytes", 10, route="/feed"))
    ),
    "warning raised": edit_budgets(lambda game: game["budgets"][2].update(max=999)),
}


@pytest.mark.parametrize("case", NOT_SHRUNK)
def test_a_change_that_weakens_nothing_passes(tmp_path, case):
    result = shrunk(tmp_path, NOT_SHRUNK[case])

    assert result.code == 0, result.text


def test_the_order_of_keys_and_the_layout_of_a_file_do_not_matter(tmp_path):
    base = write_repo(tmp_path / "base", BASE)
    head = write_repo(tmp_path / "head", BASE)
    for path in head.rglob("*.json"):
        value = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps(value, indent=4, sort_keys=True), encoding="utf-8")

    assert call("check", "--shrunk", base, head).code == 0


def test_the_first_scenarios_and_budgets_of_a_repo_shrink_nothing(tmp_path):
    base = write_repo(tmp_path / "base", {"scenarios": {}, "budgets": None})
    head = write_repo(tmp_path / "head", BASE)

    result = call("check", "--shrunk", base, head)

    assert result.code == 0, result.text


def test_a_deleted_budget_file_does_not_pass(tmp_path):
    base = write_repo(tmp_path / "base", BASE)
    head = write_repo(tmp_path / "head", BASE | {"budgets": None})

    assert call("check", "--shrunk", base, head).code != 0


def test_one_directory_is_a_usage_error(tmp_path):
    assert call("check", "--shrunk", write_repo(tmp_path / "base", BASE)).code == 2


def test_the_command_line_returns_the_exit_code(tmp_path):
    base = write_repo(tmp_path / "base", BASE)
    weaker = copy.deepcopy(BASE)
    remove_scenario(weaker)
    head = write_repo(tmp_path / "head", weaker)

    codes = [
        subprocess.run(
            [sys.executable, "-m", "perf.check", "--shrunk", *pair],
            check=False,
            cwd=ROOT,
            capture_output=True,
            timeout=60,
        ).returncode
        for pair in ((base, head), (head, base))
    ]

    assert codes == [1, 0]

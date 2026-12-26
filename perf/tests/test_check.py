"""python -m perf.check: pass or fail on count budgets (PERF-005)."""

import json
import subprocess
import sys

import pytest
from evidence_builder import (
    FEED,
    GAME,
    LIKES_FP,
    POSTS_FP,
    ROOT,
    budget,
    budgets,
    call,
    edit_json,
    has_number,
    iteration,
    page,
    request,
    scenario,
    write_json,
    write_run,
)

THREE = [(POSTS_FP, 5), (LIKES_FP, 5), (LIKES_FP, 5)]
USERS = request("/users/{id}", [(POSTS_FP, 5)])


def check(tmp_path, run, config):
    return call("check", run, "--budgets", write_json(tmp_path / "budgets.json", config))


def feed_budget(*entries, **expect_spans):
    return budgets(home_feed={"budgets": list(entries), **expect_spans})


def feed_run(tmp_path, *statement_counts, name="run"):
    """One iteration per count, each with one request for /feed and one for /users/{id}."""
    samples = [
        iteration(f"t{n}", request(queries=[(POSTS_FP, 5)] * count), USERS, number=n)
        for n, count in enumerate(statement_counts)
    ]
    return write_run(tmp_path / name, samples)


def single(tmp_path, *requests, **options):
    return write_run(tmp_path / "run", [iteration("t1", *requests, **options)])


# --- Statement counts ---

STATEMENTS = budget("statements", 3, route="/feed")


def test_a_planted_statement_fails_and_the_unchanged_run_passes(tmp_path):
    # The extra statement is in one sample of three: a median would hide it.
    config = feed_budget(STATEMENTS, budget("statements", 1, route="/users/{id}"))

    unchanged = check(tmp_path, feed_run(tmp_path, 3, 3, 3), config)
    planted = check(tmp_path, feed_run(tmp_path, 3, 4, 3, name="planted"), config)

    assert unchanged.code == 0, unchanged.text
    assert planted.code == 1
    (line,) = [
        line
        for line in planted.text.splitlines()
        if FEED in line and "/feed" in line and has_number(line, 4)
    ]
    assert has_number(line, 3)
    assert "statements" in line


def test_the_budget_is_per_request_and_not_per_iteration(tmp_path):
    feed = request(queries=THREE)

    assert check(tmp_path, single(tmp_path, feed, feed), feed_budget(STATEMENTS)).code == 0


def test_the_second_request_of_an_iteration_is_judged_too(tmp_path):
    run = single(tmp_path, request(queries=THREE), request(queries=[*THREE, (POSTS_FP, 5)]))

    assert check(tmp_path, run, feed_budget(STATEMENTS)).code == 1


def test_failed_iterations_and_unmeasured_requests_are_not_judged(tmp_path):
    heavy = request(queries=THREE * 3, response_bytes=9999)
    run = write_run(
        tmp_path / "run",
        [
            iteration("t1", heavy | {"measured": False}, request(queries=THREE)),
            iteration("t2", heavy, completed=False),
        ],
    )
    config = feed_budget(STATEMENTS, budget("response_bytes", 500, route="/feed"))

    result = check(tmp_path, run, config)

    assert result.code == 0, result.text


def test_a_traced_request_without_statements_counts_zero(tmp_path):
    config = feed_budget(budget("statements", 0, route="/feed"))

    assert check(tmp_path, single(tmp_path, request()), config).code == 0


def test_statements_of_a_request_that_was_never_traced_are_unknown_and_not_zero(tmp_path):
    run = single(tmp_path, request(traced=False))

    assert check(tmp_path, run, feed_budget(STATEMENTS)).code != 0


# --- Bytes, timings and levels ---


@pytest.mark.parametrize(("maximum", "code"), [(620, 0), (619, 1)])
def test_response_bytes_are_judged_by_the_largest_response(tmp_path, maximum, code):
    run = write_run(
        tmp_path / "run",
        [
            iteration(f"t{n}", request(response_bytes=size))
            for n, size in enumerate([500, 620, 510])
        ],
    )

    result = check(tmp_path, run, feed_budget(budget("response_bytes", maximum, route="/feed")))

    assert result.code == code, result.text
    if code:
        assert has_number(result.text, 620)


@pytest.mark.parametrize(("maximum", "code"), [(950, 0), (949, 1)])
def test_bundle_bytes_are_judged_by_the_largest_page(tmp_path, maximum, code):
    run = write_run(
        tmp_path / "run",
        [
            iteration(f"t{n}", request(), page=page(js_bytes=size))
            for n, size in enumerate([900, 950, 910])
        ],
    )

    result = check(tmp_path, run, feed_budget(budget("js_bytes", maximum)))

    assert result.code == code, result.text


@pytest.mark.parametrize("reported", [None, page(js_bytes=None)], ids=["no page", "null metric"])
def test_a_hard_budget_on_a_metric_that_was_not_reported_does_not_pass(tmp_path, reported):
    run = single(tmp_path, request(), page=reported)

    assert check(tmp_path, run, feed_budget(budget("js_bytes", 1000))).code != 0


@pytest.mark.parametrize("route", [None, "/feed"], ids=["whole scenario", "one route"])
def test_a_timing_over_its_budget_only_warns(tmp_path, route):
    run = single(tmp_path, request())
    slow = feed_budget(budget("duration_ms", 1, "warn", route))
    fine = feed_budget(budget("duration_ms", 10_000, "warn", route))

    result = check(tmp_path, run, slow)

    assert result.code == 0
    assert "warn" in result.text.lower()
    assert FEED in result.text
    assert FEED not in "".join(
        line for line in check(tmp_path, run, fine).text.splitlines() if "warn" in line.lower()
    )


@pytest.mark.parametrize("level", ["warn", "info"])
def test_a_count_over_a_budget_that_is_not_hard_does_not_fail(tmp_path, level):
    config = feed_budget(budget("statements", 1, level, "/feed"))

    assert check(tmp_path, single(tmp_path, request(queries=THREE)), config).code == 0


# --- Missing evidence ---


def test_a_budgeted_scenario_that_did_not_run_fails(tmp_path):
    config = budgets(home_feed={}, game_page={"budgets": [budget("js_bytes", 1000)]})

    result = check(tmp_path, single(tmp_path, request()), config)

    assert result.code == 1
    assert GAME in result.text


@pytest.mark.parametrize("failed", [0, 2], ids=["no samples", "every sample failed"])
def test_a_budgeted_scenario_without_a_completed_sample_fails(tmp_path, failed):
    samples = [iteration(f"t{n}", request(queries=THREE), completed=False) for n in range(failed)]

    result = check(tmp_path, write_run(tmp_path / "run", samples), feed_budget(STATEMENTS))

    assert result.code == 1
    assert FEED in result.text


@pytest.mark.parametrize("unmeasured", [False, True], ids=["never requested", "only unmeasured"])
def test_a_budgeted_route_that_is_missing_fails(tmp_path, unmeasured):
    before = [request(queries=THREE, measured=False)] if unmeasured else []

    result = check(tmp_path, single(tmp_path, *before, USERS), feed_budget(STATEMENTS))

    assert result.code == 1
    assert FEED in result.text
    assert "/feed" in result.text


def test_an_expected_span_must_be_under_its_own_route(tmp_path):
    # db.query runs under /users/{id} only.
    run = single(tmp_path, request(), USERS)
    present = {"/feed": ["db.connect", "fastapi.endpoint"], "/users/{id}": ["db.query"]}

    passed = check(tmp_path, run, feed_budget(expect_spans=present))
    failed = check(tmp_path, run, feed_budget(expect_spans={"/feed": ["db.connect", "db.query"]}))

    assert passed.code == 0, passed.text
    assert failed.code == 1
    for name in (FEED, "/feed", "db.query"):
        assert name in failed.text


def test_an_expected_span_under_another_scenario_does_not_help(tmp_path):
    run = write_run(
        tmp_path / "run",
        [
            iteration("t1", request()),
            iteration("t2", request(queries=THREE), scenario=GAME),
        ],
        scenarios=[scenario(), scenario(GAME)],
    )

    result = check(tmp_path, run, feed_budget(expect_spans={"/feed": ["db.query"]}))

    assert result.code == 1


# --- Invalid budgets ---


@pytest.mark.parametrize("route", [None, "/feed"], ids=["whole scenario", "one route"])
def test_a_hard_budget_on_a_timing_is_invalid_even_when_it_is_met(tmp_path, route):
    config = feed_budget(budget("duration_ms", 10_000, "hard", route))

    result = check(tmp_path, single(tmp_path, request()), config)

    assert result.code == 2
    assert "duration_ms" in result.text


@pytest.mark.parametrize(
    "change",
    [
        lambda config, feed, entry: config.update(schema=2),
        lambda config, feed, entry: config.update(comment="x"),
        lambda config, feed, entry: feed.update(wieght=2),
        lambda config, feed, entry: feed.pop("weight"),
        lambda config, feed, entry: feed.update(weight="2"),
        lambda config, feed, entry: entry.update(maximum=3),
        lambda config, feed, entry: entry.update(metric="queries"),
        lambda config, feed, entry: entry.update(level="HARD"),
        lambda config, feed, entry: entry.update(max="3"),
        lambda config, feed, entry: entry.pop("max"),
        lambda config, feed, entry: entry.pop("level"),
        lambda config, feed, entry: entry.pop("route"),
    ],
    ids=[
        "schema",
        "unknown key",
        "unknown scenario key",
        "no weight",
        "text weight",
        "unknown budget key",
        "unknown metric",
        "unknown level",
        "text max",
        "no max",
        "no level",
        "no route for a count per request",
    ],
)
def test_a_budget_file_that_breaks_the_format_is_invalid(tmp_path, change):
    run = single(tmp_path, request(queries=THREE))
    config = feed_budget(dict(STATEMENTS))
    assert check(tmp_path, run, config).code == 0
    feed = config["scenarios"][FEED]
    change(config, feed, feed["budgets"][0])

    result = check(tmp_path, run, config)

    assert result.code == 2
    assert result.text.strip()


def test_missing_or_broken_files_are_invalid_input(tmp_path):
    run = single(tmp_path, request())
    config = write_json(tmp_path / "good.json", budgets(home_feed={}))
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")

    assert call("check", run, "--budgets", config).code == 0
    assert call("check", run, "--budgets", broken).code == 2
    assert call("check", run, "--budgets", tmp_path / "absent.json").code == 2
    assert call("check", tmp_path / "absent", "--budgets", config).code == 2
    assert call("check").code == 2


def test_a_run_without_a_provenance_key_is_invalid_input(tmp_path):
    run = single(tmp_path, request())
    edit_json(run / "run.json", lambda value: value["meta"].pop("commit"))

    result = check(tmp_path, run, budgets(home_feed={}))

    assert result.code == 2
    assert "commit" in result.text


# --- The schema file and the command line ---


def enums(node):
    if isinstance(node, dict):
        if isinstance(node.get("enum"), list):
            yield frozenset(node["enum"])
        node = list(node.values())
    if isinstance(node, list):
        for item in node:
            yield from enums(item)


def test_the_schema_file_describes_the_budgets():
    text = (ROOT / "perf" / "budgets.schema.json").read_text(encoding="utf-8")

    found = set(enums(json.loads(text)))
    assert {"statements", "response_bytes", "js_bytes", "duration_ms"} in found
    assert {"hard", "warn", "info"} in found
    for key in ("schema", "scenarios", "weight", "expect_spans", "budgets", "route", "max"):
        assert f'"{key}"' in text
    assert '"additionalProperties": false' in text


def test_the_command_line_returns_the_exit_code(tmp_path):
    run = single(tmp_path, request(queries=THREE))
    codes = []
    for maximum, level in ((3, "hard"), (2, "hard"), (2, "wrong")):
        config = feed_budget(budget("statements", maximum, level, "/feed"))
        path = write_json(tmp_path / "budgets.json", config)
        command = [sys.executable, "-m", "perf.check", run, "--budgets", path]
        codes.append(
            subprocess.run(
                command, check=False, cwd=ROOT, capture_output=True, timeout=60
            ).returncode
        )

    assert codes == [0, 1, 2]

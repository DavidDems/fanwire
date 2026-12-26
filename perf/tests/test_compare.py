"""python -m perf.compare: two runs of the same thing, count by count (PERF-005)."""

import re
import subprocess
import sys

import pytest
from evidence_builder import (
    FEED,
    GAME,
    LIKES_FP,
    META,
    POSTS_FP,
    ROOT,
    call,
    edit_json,
    iteration,
    lines_with,
    page,
    request,
    scenario,
    write_run,
)

NOISE = "within noise"


def run_of(directory, *requests, js_bytes=900, **options):
    samples = [
        iteration(f"t{n}", *requests, number=n, page=page(js_bytes=js_bytes)) for n in range(3)
    ]
    return write_run(directory, samples, **options)


def timed_run(directory, durations):
    """Iterations that last this long. The request takes 20 less and the backend always 20."""
    samples = [
        iteration(f"t{n}", request(handler=0, network=duration - 40), number=n)
        for n, duration in enumerate(durations)
    ]
    return write_run(directory, samples, meta={"commit": directory.name})


# --- Counts ---


def test_each_count_is_reported_with_its_exact_change_per_scenario_and_route(tmp_path):
    three = [(POSTS_FP, 5), (LIKES_FP, 5), (LIKES_FP, 5)]
    base = run_of(
        tmp_path / "base",
        request(queries=three, response_bytes=500),
        request("/users/{id}", [(POSTS_FP, 5), (POSTS_FP, 5)], response_bytes=70),
    )
    head = run_of(
        tmp_path / "head",
        request(queries=[*three, (LIKES_FP, 5)], response_bytes=620),
        request("/users/{id}", [(POSTS_FP, 5)], response_bytes=70),
        js_bytes=950,
        meta={"commit": "d" * 40},
    )

    result = call("compare", base, head)

    assert result.code == 0, result.text
    for parts, change in [
        ((FEED, "/feed", 3, 4), r"\+1"),
        ((FEED, "/users/{id}", 2, 1), r"[-\u2212]1"),
        ((FEED, "/feed", 500, 620), r"\+120"),
        ((FEED, 900, 950), r"\+50"),
    ]:
        rows = lines_with(result.text, *parts)
        assert rows, (parts, result.text)
        assert any(re.search(rf"(?<!\d){change}(?:\.0+)?(?![\d.])", row) for row in rows), rows
        assert not any(NOISE in row for row in rows), "a count has no noise"


def test_a_run_compared_with_itself_shows_no_change(tmp_path):
    run = run_of(tmp_path / "run", request(queries=[(POSTS_FP, 5)]))

    result = call("compare", run, run)

    assert result.code == 0
    assert FEED in result.text
    # A change of +0 is fine; the +00:00 of a time too.
    assert not re.search(r"\+\d*[1-9]", result.text)


def test_a_route_that_only_one_run_requested_is_named(tmp_path):
    base = run_of(tmp_path / "base", request(), request("/gone"))
    head = run_of(tmp_path / "head", request(), request("/added"))

    result = call("compare", base, head)

    assert "/gone" in result.text
    assert "/added" in result.text


def test_failed_iterations_and_unmeasured_requests_are_not_compared(tmp_path):
    feed = request(queries=[(POSTS_FP, 5)])
    heavy = request(queries=[(POSTS_FP, 5)] * 7, response_bytes=777)
    base = write_run(tmp_path / "base", [iteration("t0", feed), iteration("t1", feed)])
    head = write_run(
        tmp_path / "head",
        [
            iteration("t0", heavy | {"measured": False}, feed),
            iteration("t1", heavy, completed=False),
        ],
    )

    result = call("compare", base, head)

    assert result.code == 0, result.text
    assert not lines_with(result.text, "/feed", 777)
    assert not lines_with(result.text, "/feed", 1, 7)


# --- Timings ---


@pytest.mark.parametrize("duration", [122, 138], ids=["near the median", "near the slowest"])
def test_a_timing_inside_the_spread_of_the_base_is_within_noise(tmp_path, duration):
    # Base 100..140 with median 120: 122 is +2 and 138 is +18, both inside the samples' range.
    base = timed_run(tmp_path / "base", [100, 140, 120, 110, 130])
    head = timed_run(tmp_path / "head", [duration] * 5)

    result = call("compare", base, head)

    assert result.code == 0, result.text
    rows = lines_with(result.text, FEED, 120, duration)
    assert rows, result.text
    assert all(NOISE in row for row in rows), rows
    # The spread stands beside the change.
    assert lines_with(result.text, FEED, 120, duration, duration - 120), rows


@pytest.mark.parametrize("duration", [300, 40], ids=["slower", "faster"])
def test_a_timing_outside_the_spread_of_the_base_is_not_noise(tmp_path, duration):
    # +180 and -80 are larger than the whole range of 40, and 300 and 40 lie outside 100..140.
    base = timed_run(tmp_path / "base", [100, 140, 120, 110, 130])
    head = timed_run(tmp_path / "head", [duration] * 5)

    result = call("compare", base, head)

    assert result.code == 0, "a timing never fails a comparison"
    rows = lines_with(result.text, FEED, 120, duration)
    assert rows, result.text
    assert not any(NOISE in row for row in rows), rows


def test_the_spread_of_the_head_does_not_count(tmp_path):
    # Head 100..500, median 300. Only the base's own samples say what noise is.
    base = timed_run(tmp_path / "base", [119, 120, 121])
    head = timed_run(tmp_path / "head", [100, 300, 500])

    rows = lines_with(call("compare", base, head).text, FEED, 120, 300)

    assert rows
    assert not any(NOISE in row for row in rows), rows


def test_one_base_sample_has_no_spread_to_hide_a_change_in(tmp_path):
    base = timed_run(tmp_path / "base", [120])
    head = timed_run(tmp_path / "head", [150])

    result = call("compare", base, head)

    assert result.code == 0, result.text
    rows = lines_with(result.text, FEED, 120, 150)
    assert rows
    assert not any(NOISE in row for row in rows), rows


@pytest.mark.parametrize("failed", [0, 2], ids=["no samples", "every sample failed"])
def test_a_run_without_a_completed_sample_is_never_within_noise(tmp_path, failed):
    base = timed_run(tmp_path / "base", [110, 120, 130])
    samples = [iteration(f"t{n}", request(), completed=False) for n in range(failed)]
    head = write_run(tmp_path / "head", samples)

    result = call("compare", base, head)

    assert FEED in result.text
    assert NOISE not in result.text


# --- Runs that cannot be compared ---


def change_hash(run):
    run["scenarios"][1]["sha256"] = "cd" * 32


def drop_scenario(run):
    del run["scenarios"][1]


def change_iterations(run):
    run["scenarios"][1]["iterations"] = 4


def change_seed(run):
    run["meta"]["seed_counts"]["posts"] = 20501


def drop_seed_table(run):
    del run["meta"]["seed_counts"]["posts"]


def change_instrumentation(run):
    run["meta"]["instrumentation_version"] = "instr-8"


@pytest.mark.parametrize("swap", [False, True], ids=["head differs", "base differs"])
@pytest.mark.parametrize(
    ("change", "named"),
    [
        (change_hash, [GAME, "sha256|hash"]),
        (drop_scenario, [GAME]),
        (change_iterations, [GAME, "iterations", "3", "4"]),
        (change_seed, ["seed", "posts", "20500", "20501"]),
        (drop_seed_table, ["seed", "posts"]),
        (change_instrumentation, ["instrumentation", "instr-7", "instr-8"]),
    ],
)
def test_runs_of_different_things_are_refused_and_the_difference_is_named(
    tmp_path, change, named, swap
):
    scenarios = [scenario(), scenario(GAME)]
    base = run_of(tmp_path / "base", request(), scenarios=scenarios)
    head = run_of(tmp_path / "head", request(), scenarios=scenarios)
    assert call("compare", base, head).code == 0
    edit_json(head / "run.json", change)

    result = call("compare", *((head, base) if swap else (base, head)))

    assert result.code == 1
    for pattern in named:
        assert re.search(pattern, result.text, re.IGNORECASE), (pattern, result.text)
    assert NOISE not in result.text


def test_a_run_without_a_provenance_key_is_invalid_input(tmp_path):
    run = run_of(tmp_path / "run", request())
    broken = run_of(tmp_path / "broken", request())
    edit_json(broken / "run.json", lambda value: value["meta"].pop("seed_counts"))

    result = call("compare", run, broken)

    assert result.code == 2
    assert "seed_counts" in result.text


def test_a_call_with_one_run_is_a_usage_error(tmp_path):
    assert call("compare", tmp_path).code == 2


def test_the_command_line_returns_the_exit_code(tmp_path):
    base = run_of(tmp_path / "base", request())
    head = run_of(tmp_path / "head", request(), meta={"instrumentation_version": "instr-8"})
    assert META["instrumentation_version"] == "instr-7"

    codes = [
        subprocess.run(
            [sys.executable, "-m", "perf.compare", base, other],
            check=False,
            cwd=ROOT,
            capture_output=True,
            timeout=60,
        ).returncode
        for other in (base, head)
    ]

    assert codes == [0, 1]

"""python -m perf.report: the ranked bottlenecks and the readable report (PERF-005)."""

import json
import os
import random
import re
import subprocess
import sys

import pytest
from evidence_builder import (
    FEED,
    GAME,
    LIKES_FP,
    META,
    OTHER_FP,
    POSTS_FP,
    ROOT,
    budgets,
    call,
    edit_json,
    has_number,
    iteration,
    lines_with,
    ms,
    page,
    request,
    scenario,
    write_json,
    write_run,
)
from span_builder import span

KINDS = {"measured", "derived", "estimated", "uninstrumented", "uncorrelated"}
COMPONENTS = {"browser", "network", "framework", "handler", "connection", "statement"}
NOT_MEASURED = ["cloudfront", "api gateway", "lambda", "rds", "react"]
# One statement runs twice, so its bottleneck is on the critical path twice.
QUERIES = [(POSTS_FP, 20), (LIKES_FP, 6), (POSTS_FP, 6)]


def report(tmp_path, run, *, out="out", weights=None, notes=None):
    """Runs the command, which must succeed, and returns the output directory."""
    result = try_report(tmp_path, run, out=out, weights=weights, notes=notes)
    assert result.code == 0, result.text
    return tmp_path / out


def try_report(tmp_path, run, *, out="out", weights=None, notes=None):
    weights = {"home_feed": 1, "game_page": 1} if weights is None else weights
    config = budgets(**{key: {"weight": weight} for key, weight in weights.items()})
    arguments = [run, "--out", tmp_path / out]
    arguments += ["--budgets", write_json(tmp_path / "budgets.json", config)]
    if notes is not None:
        arguments += ["--annotations", write_json(tmp_path / "annotations.json", notes)]
    return call("report", *arguments)


def registry(out):
    return json.loads((out / "bottlenecks.json").read_text(encoding="utf-8"))


def summary(out):
    return (out / "summary.md").read_text(encoding="utf-8")


def contents(out):
    return {p.relative_to(out).as_posix(): p.read_bytes() for p in out.rglob("*") if p.is_file()}


def by_key(out):
    entries = registry(out)["bottlenecks"]
    keyed = {(e["scenario"], e["component"], e["route"], e["fingerprint"]): e for e in entries}
    assert len(keyed) == len(entries), "one bottleneck is listed twice"
    return keyed


def path_times(out, scenario_id=FEED):
    """Critical-path ms by (component, route, fingerprint), without the zeros."""
    return {
        key[1:]: entry["critical_path_ms"]["value"]
        for key, entry in by_key(out).items()
        if key[0] == scenario_id and entry["critical_path_ms"]["value"]
    }


def one_run(tmp_path, *requests, name="run", **options):
    return write_run(tmp_path / name, [iteration("t1", *requests)], **options)


def two_scenario_run(tmp_path, name="run", prefix="", **options):
    return write_run(
        tmp_path / name,
        [
            iteration(f"{prefix}f1", request(queries=QUERIES)),
            iteration(f"{prefix}f2", request(queries=QUERIES), number=1, tail=30),
            iteration(f"{prefix}g1", request("/games/{id}", [(POSTS_FP, 9)]), scenario=GAME),
        ],
        scenarios=[scenario(), scenario(GAME, expect_routes=["/games/{id}"])],
        **options,
    )


# --- Scores ---


def test_scores_are_the_critical_path_time_of_each_component_times_the_weight(tmp_path):
    # Root 0..100, request 10..90, backend 60 of the request's 80.
    #   browser     10 before and 10 after the request                              = 20
    #   network     80 - 60                                                          = 20
    #   framework   dependencies 10 - 4, serialization 8, the server span's own 2    = 16
    #   connection  4
    #   handler     endpoint 40 - 20 - 6 - 6                                         = 8
    #   statements  posts 20 + 6 = 26, likes 6. All together 100, the whole root.
    out = report(tmp_path, one_run(tmp_path, request(queries=QUERIES)), weights={"home_feed": 3})

    expected = {
        ("browser", None, None): 20,
        ("network", "/feed", None): 20,
        ("framework", "/feed", None): 16,
        ("connection", "/feed", None): 4,
        ("handler", "/feed", None): 8,
        ("statement", "/feed", POSTS_FP): 26,
        ("statement", "/feed", LIKES_FP): 6,
    }
    assert path_times(out) == pytest.approx(expected)
    for (_, *key), entry in by_key(out).items():
        assert entry["score"]["value"] == pytest.approx(3 * expected.get(tuple(key), 0))
        assert entry["weight"] == 3
        assert entry["trace_ids"] == ["t1"]
    assert registry(out)["bottlenecks"][0]["fingerprint"] == POSTS_FP


def test_work_that_ran_beside_the_critical_path_gets_no_time(tmp_path):
    # Two requests at once: /slow 5..80 finished last, so /fast 0..50 has only 0..5.
    # The root 0..100 keeps 80..100.
    spans, sample = iteration("t1", request("/fast"), request("/slow"))
    times = {"t1-root": (0, 100), "t1-r0": (0, 50), "t1-r1": (5, 80)}
    spans = [
        s | {"start_ns": ms(times[s["span_id"]][0]), "end_ns": ms(times[s["span_id"]][1])}
        for s in spans
        if s["span_id"] in times
    ]
    sample["duration_ms"] = 100
    for listed, duration in zip(sample["requests"], (50, 75), strict=True):
        listed["duration_ms"] = duration

    out = report(tmp_path, write_run(tmp_path / "run", [(spans, sample)]))

    assert path_times(out) == pytest.approx(
        {("browser", None, None): 20, ("network", "/fast", None): 5, ("network", "/slow", None): 75}
    )


def test_a_route_requested_twice_is_one_bottleneck_with_the_sum(tmp_path):
    feed = request(queries=[(POSTS_FP, 5)])
    out = report(tmp_path, one_run(tmp_path, feed, request("/users/{id}"), feed))

    times = path_times(out)
    assert times["statement", "/feed", POSTS_FP] == pytest.approx(10)
    assert times["network", "/feed", None] == pytest.approx(40)
    assert times["network", "/users/{id}", None] == pytest.approx(20)


def test_only_the_typical_completed_trace_is_used(tmp_path):
    # Completed 100, 110 and 200: the median is 110. With the failed 50 and 60 it would be 100.
    feed = request(network=20, handler=40)  # 80
    fast = request(network=0, handler=10)  # 30
    run = write_run(
        tmp_path / "run",
        [
            iteration("slow", feed, tail=110),
            iteration("typical", feed, tail=20),
            iteration("quick", feed),
            iteration("failed1", fast, completed=False),
            iteration("failed2", fast, completed=False, tail=20),
        ],
    )

    out = report(tmp_path, run)

    assert {tuple(e["trace_ids"]) for e in registry(out)["bottlenecks"]} == {("typical",)}
    assert path_times(out)["browser", None, None] == pytest.approx(30)


def test_a_request_made_before_the_measurement_gets_no_bottleneck(tmp_path):
    setup = request("/setup", [(OTHER_FP, 50)], measured=False)
    out = report(tmp_path, one_run(tmp_path, setup, request(queries=[(POSTS_FP, 5)])))

    assert not [key for key in path_times(out) if key[1] == "/setup" or key[2] == OTHER_FP]
    assert path_times(out)["statement", "/feed", POSTS_FP] == pytest.approx(5)


def test_a_trace_that_belongs_to_no_sample_changes_nothing(tmp_path):
    # A health check or a warm-up is traced as well.
    stray, _ = iteration("stray", request("/health", [(OTHER_FP, 500)]))
    alone = span("s", 0, ms(900), trace="health", clock="backend") | {"name": "GET /health"}
    iterations = [iteration("t1", request(queries=QUERIES))]

    plain = report(tmp_path, write_run(tmp_path / "plain", iterations), out="out1")
    noisy_run = write_run(tmp_path / "noisy", iterations, extra_spans=[*stray, alone])
    noisy = report(tmp_path, noisy_run, out="out2")

    assert contents(plain) == contents(noisy)


def test_backend_spans_that_fit_nowhere_are_reported_and_never_scored(tmp_path):
    # The server span is longer than the request that caused it.
    spans, sample = iteration("t1", request(queries=[(POSTS_FP, 5)]))
    for record in spans:
        if record["name"] == "GET /feed":
            record["end_ns"] += ms(500)

    out = report(tmp_path, write_run(tmp_path / "run", [(spans, sample)]))

    # 20 of the root and the whole request: network 20 + backend 33.
    assert path_times(out) == pytest.approx(
        {("browser", None, None): 20, ("network", "/feed", None): 53}
    )
    assert "uncorrelated" in summary(out)


def test_the_weight_changes_the_score_and_not_the_time(tmp_path):
    run = two_scenario_run(tmp_path)
    before = by_key(report(tmp_path, run, out="out1", weights={"home_feed": 1, "game_page": 1}))
    after = by_key(report(tmp_path, run, out="out2", weights={"home_feed": 1, "game_page": 50}))

    assert before.keys() == after.keys()
    for key, old in before.items():
        new, factor = after[key], 50 if key[0] == GAME else 1
        assert new["id"] == old["id"]
        assert new["critical_path_ms"] == old["critical_path_ms"]
        assert new["score"]["value"] == pytest.approx(factor * old["score"]["value"])
    ranked = registry(tmp_path / "out2")["bottlenecks"]
    assert ranked[0]["scenario"] == GAME


def test_the_highest_score_comes_first_and_ties_are_ordered_by_id(tmp_path):
    routes = ["/a", "/b", "/c", "/d", "/e"]
    out = report(tmp_path, one_run(tmp_path, *[request(route) for route in routes]))

    entries = registry(out)["bottlenecks"]
    order = [(-entry["score"]["value"], entry["id"]) for entry in entries]
    assert order == sorted(order)
    # The five equal requests make at least five tied entries per component.
    assert len({score for score, _ in order}) <= len(order) - 4


def test_an_id_stays_the_same_on_another_commit_with_other_traces_and_times(tmp_path):
    base = by_key(report(tmp_path, two_scenario_run(tmp_path, "one"), out="out1"))
    later = write_run(
        tmp_path / "two",
        [
            iteration("x9", request("/new", [(OTHER_FP, 70)]), request(queries=QUERIES[:2])),
            iteration("x8", request("/games/{id}", [(POSTS_FP, 90)]), scenario=GAME),
        ],
        scenarios=[scenario(version=42, sha256="cd" * 32), scenario(GAME)],
        meta={"commit": "d" * 40, "dirty": True, "started_at": "2027-01-02T03:04:05Z"},
    )
    head = by_key(report(tmp_path, later, out="out2", weights={"home_feed": 9, "game_page": 2}))

    shared = base.keys() & head.keys()
    assert (FEED, "statement", "/feed", POSTS_FP) in shared
    assert (GAME, "statement", "/games/{id}", POSTS_FP) in shared
    assert {key: base[key]["id"] for key in shared} == {key: head[key]["id"] for key in shared}
    for entries in (base, head):
        assert len({entry["id"] for entry in entries.values()}) == len(entries)


# --- Files ---


def test_the_registry_has_exactly_the_agreed_shape(tmp_path):
    out = report(tmp_path, two_scenario_run(tmp_path))
    result = registry(out)

    assert result.keys() == {"schema", "run", "formula", "bottlenecks", "not_measured"}
    assert result["schema"] == 1
    assert "weight" in result["formula"]
    for key in ("commit", "dirty", "started_at"):
        assert result["run"][key] == META[key]
    for entry in result["bottlenecks"]:
        assert entry.keys() == {
            "id",
            "scenario",
            "component",
            "route",
            "fingerprint",
            "score",
            "critical_path_ms",
            "weight",
            "trace_ids",
        }
        assert entry["component"] in COMPONENTS
        assert entry["score"].keys() == entry["critical_path_ms"].keys() == {"value", "kind"}
        # Both are worked out, and the place of a backend span is an estimate.
        assert entry["score"]["kind"] in {"derived", "estimated"}
        assert entry["critical_path_ms"]["kind"] in {"derived", "estimated"}
        assert (entry["fingerprint"] is not None) == (entry["component"] == "statement")


def test_what_a_local_run_cannot_see_is_always_listed_as_uninstrumented(tmp_path):
    out = report(tmp_path, one_run(tmp_path, request()))

    listed = registry(out)["not_measured"]
    assert all(
        entry == {"component": entry["component"], "kind": "uninstrumented"} for entry in listed
    )
    text = summary(out).lower()
    for name in NOT_MEASURED:
        assert [entry for entry in listed if name in entry["component"].lower()], name
        assert lines_with(text, name, "uninstrumented"), name


def test_the_summary_lists_every_bottleneck_with_its_kind(tmp_path):
    out = report(tmp_path, two_scenario_run(tmp_path))

    text = summary(out)
    for entry in registry(out)["bottlenecks"]:
        rows = lines_with(text, entry["id"])
        assert rows, entry
        assert any(kind in row for row in rows for kind in KINDS), rows


def test_the_summary_says_that_the_ranking_predicts_no_gain(tmp_path):
    out = report(tmp_path, one_run(tmp_path, request()))

    assert re.search(r"not a prediction|no prediction|not predict", summary(out).lower())


def test_there_is_one_waterfall_per_scenario(tmp_path):
    files = contents(report(tmp_path, two_scenario_run(tmp_path)))

    assert files.keys() >= {"summary.md", "bottlenecks.json"}
    waterfalls = files.keys() - {"summary.md", "bottlenecks.json"}
    assert len(waterfalls) == 2
    for scenario_id, route in ((FEED, b"/feed"), (GAME, b"/games/{id}")):
        (name,) = [name for name in waterfalls if scenario_id in name]
        assert route in files[name]
        assert b"db.connect" in files[name]


def test_running_twice_or_with_lines_in_another_order_writes_identical_bytes(tmp_path):
    run = two_scenario_run(tmp_path, statements=["SELECT $1", "SELECT now()"])
    first = contents(report(tmp_path, run, out="first"))
    again = contents(report(tmp_path, run, out="first"))
    spans = run / "spans.jsonl"
    lines = spans.read_text(encoding="utf-8").splitlines(keepends=True)
    random.Random(5).shuffle(lines)
    spans.write_text("".join(lines), encoding="utf-8")
    shuffled = contents(report(tmp_path, run, out="elsewhere"))

    assert first == again == shuffled
    # Windows and CI must agree too.
    assert not [name for name, data in first.items() if b"\r" in data]


def test_the_command_line_does_the_same_in_every_process(tmp_path):
    run = two_scenario_run(tmp_path)
    config = write_json(tmp_path / "budgets.json", budgets(home_feed={}, game_page={}))
    outputs = []
    for seed in ("1", "2"):
        out = tmp_path / f"out{seed}"
        command = [sys.executable, "-m", "perf.report", run, "--out", out, "--budgets", config]
        done = subprocess.run(
            command,
            check=False,
            cwd=ROOT,
            env=os.environ | {"PYTHONHASHSEED": seed},
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert done.returncode == 0, done.stderr
        outputs.append(contents(out))

    assert outputs[0] == outputs[1]
    assert outputs[0].keys() >= {"summary.md", "bottlenecks.json"}


# --- Provenance ---


def test_the_header_shows_what_was_run_and_how_often(tmp_path):
    samples = [iteration(f"t{n}", request(), number=n) for n in range(7)]
    text = summary(report(tmp_path, write_run(tmp_path / "run", samples, meta={"dirty": True})))

    for key in ("commit", "started_at", "os", "postgres_version"):
        assert META[key] in text, key
    for key in ("cpus", "workers"):
        assert has_number(text, META[key]), key
    assert "dirty" in text.lower()
    assert lines_with(text, FEED, 41), "the scenario's version"
    assert lines_with(text, FEED, 7), "the scenario's sample size"


def test_a_clean_and_a_dirty_tree_read_differently(tmp_path):
    clean = one_run(tmp_path, request(), name="clean")
    dirty = one_run(tmp_path, request(), name="dirty", meta={"dirty": True})

    one, two = report(tmp_path, clean, out="out1"), report(tmp_path, dirty, out="out2")

    assert summary(one) != summary(two)


@pytest.mark.parametrize("key", sorted(META))
def test_a_run_without_a_provenance_key_is_rejected_by_name(tmp_path, key):
    run = one_run(tmp_path, request())
    edit_json(run / "run.json", lambda value: value["meta"].pop(key))

    result = try_report(tmp_path, run)

    assert result.code == 2
    assert key in result.text
    assert not (tmp_path / "out" / "summary.md").exists()


@pytest.mark.parametrize("key", ["id", "version", "sha256", "iterations"])
def test_a_scenario_without_a_provenance_key_is_rejected(tmp_path, key):
    run = one_run(tmp_path, request())
    edit_json(run / "run.json", lambda value: value["scenarios"][0].pop(key))

    result = try_report(tmp_path, run)

    assert result.code == 2
    assert key in result.text


def test_a_value_that_could_not_be_read_is_shown_with_its_reason(tmp_path):
    meta = {"postgres_version": None, "unavailable": {"postgres_version": "server went away"}}
    out = report(tmp_path, one_run(tmp_path, request(), meta=meta))

    assert "server went away" in summary(out)


def test_a_null_value_without_a_reason_is_rejected(tmp_path):
    result = try_report(tmp_path, one_run(tmp_path, request(), meta={"postgres_version": None}))

    assert result.code == 2
    assert "postgres_version" in result.text


def break_json(run):
    (run / "run.json").write_text("{", encoding="utf-8")


def other_schema(run):
    edit_json(run / "run.json", lambda value: value.update(schema=2))


@pytest.mark.parametrize(
    "spoil",
    [
        break_json,
        other_schema,
        lambda run: (run / "run.json").unlink(),
        lambda run: (run / "spans.jsonl").unlink(),
        lambda run: (run / "spans.jsonl").write_text("{}\n", encoding="utf-8"),
    ],
    ids=["not JSON", "schema 2", "no run.json", "no spans.jsonl", "a broken span"],
)
def test_an_unreadable_run_is_invalid_input(tmp_path, spoil):
    run = one_run(tmp_path, request())
    spoil(run)

    result = try_report(tmp_path, run)

    assert result.code == 2
    assert result.text.strip()


def test_a_call_without_a_run_is_a_usage_error():
    assert call("report").code == 2


# --- Few or no samples ---


@pytest.mark.parametrize("failed", [0, 3], ids=["no samples", "every sample failed"])
def test_a_run_without_a_completed_sample_reports_no_bottleneck(tmp_path, failed):
    samples = [
        iteration(f"t{n}", request(queries=QUERIES), number=n, completed=False)
        for n in range(failed)
    ]

    out = report(tmp_path, write_run(tmp_path / "run", samples))

    assert registry(out)["bottlenecks"] == []
    assert FEED in summary(out)
    assert len(registry(out)["not_measured"]) >= len(NOT_MEASURED)


# --- Notes ---


def without_opinions(text):
    """The summary without its opinion section, and that section."""
    kept, section, level = [], [], None
    for line in text.splitlines():
        heading = re.match(r"(#+) ", line)
        if heading and (level is None or len(heading[1]) <= level):
            level = len(heading[1]) if "opinion" in line.lower() else None
        (kept if level is None else section).append(line)
    return "\n".join(kept).rstrip(), "\n".join(section)


def test_notes_appear_as_opinion_and_change_nothing_else(tmp_path):
    run = two_scenario_run(tmp_path)
    bare = report(tmp_path, run, out="bare")
    # The last one gets the note: a note must not lift it.
    noted = registry(bare)["bottlenecks"][-1]["id"]
    notes = {noted: "Probably the missing index", "gone-since-the-last-run": "Fixed in May"}

    out = report(tmp_path, run, out="noted", notes=notes)

    before, after = contents(bare), contents(out)
    del before["summary.md"], after["summary.md"]
    assert before == after
    facts, opinions = without_opinions(summary(out))
    assert "Probably the missing index" in opinions
    assert noted in opinions
    assert "Probably the missing index" not in facts
    assert facts == without_opinions(summary(bare))[0]


# --- Markdown ---


def assert_tables_are_whole(text):
    """Every row of a table has as many cells as its header."""
    block = []
    for line in [*text.splitlines(), ""]:
        if line.startswith("|"):
            block.append(len(re.findall(r"(?<!\\)\|", line)))
        else:
            assert len(set(block)) <= 1, f"broken table before {line!r}"
            block = []


def test_a_note_cannot_break_out_of_its_place(tmp_path):
    run = one_run(tmp_path, request())
    noted = registry(report(tmp_path, run))["bottlenecks"][0]["id"]
    note = "left | right\n# Forged heading\n| forged | row |\r\n## Forged too"

    text = summary(report(tmp_path, run, notes={noted: note}))

    assert "left" in text
    assert "Forged heading" in text
    assert not re.search(r"^\s*(#+ *|\| *)[Ff]orged", text, re.MULTILINE)
    assert_tables_are_whole(text)


def test_a_statement_cannot_break_a_table(tmp_path):
    query = "SELECT a || b\n# Forged heading\n| forged | FROM posts"
    slow = request(queries=[(POSTS_FP, 50)], query_attributes={"db.query.text": query})

    text = summary(report(tmp_path, one_run(tmp_path, slow, statements=[query])))

    assert not re.search(r"^\s*(#+ *|\| *)[Ff]orged", text, re.MULTILINE)
    assert_tables_are_whole(text)


# --- Private data ---

TOKEN = "eyJtokenMARKER.payloadMARKER.signature"
RAW_URL = "http://localhost:8002/posts/918273645?q=searchMARKER"


@pytest.mark.parametrize(
    "query",
    [
        "SELECT * FROM users WHERE email = 'paramMARKER@example.com'",
        "SELECT 'it''s paramMARKER' FROM users",
        r"SELECT E'it\'s paramMARKER' FROM users",
        "SELECT $tag$it's paramMARKER$tag$ FROM users",
        "SELECT 1 /* paramMARKER */ FROM users -- paramMARKER",
        "SELECT * FROM posts WHERE id = 918273645",
        "SET application_name = 'paramMARKER",
    ],
    ids=["quoted", "doubled quote", "escaped quote", "dollar", "comment", "number", "unclosed"],
)
def test_no_output_holds_a_token_a_parameter_or_a_raw_url(tmp_path, query):
    leaky = request(
        queries=[(POSTS_FP, 50)],
        name=f"GET {RAW_URL}",
        attributes={
            "url.full": RAW_URL,
            "url.query": "q=searchMARKER",
            "http.request.header.authorization": f"Bearer {TOKEN}",
        },
        query_attributes={
            "db.query.text": query,
            "db.query.parameter.0": "paramMARKER",
            "exception.message": f"bad value paramMARKER from {TOKEN}",
        },
    )
    run = one_run(tmp_path, leaky, statements=[query])
    config = budgets(
        home_feed={
            "expect_spans": {"/feed": ["db.missing"]},
            "budgets": [{"metric": "statements", "route": "/feed", "max": 0, "level": "hard"}],
        }
    )

    result = try_report(tmp_path, run)
    files = contents(tmp_path / "out")
    checked = call("check", run, "--budgets", write_json(tmp_path / "strict.json", config))
    compared = call("compare", run, run)

    assert (result.code, checked.code, compared.code) == (0, 1, 0)
    outputs = {name: data.decode("utf-8") for name, data in files.items()}
    outputs |= {"report": result.text, "check": checked.text, "compare": compared.text}
    assert outputs["summary.md"]
    for name, text in outputs.items():
        for secret in ("MARKER", "918273645", "localhost:8002"):
            assert secret not in text, f"{secret} is in {name}"


# --- Every number has a kind ---


def numbers_without_kind(value, path=""):
    if isinstance(value, dict):
        for key, item in value.items():
            is_number = isinstance(item, int | float) and not isinstance(item, bool)
            if is_number and value.get("kind") not in KINDS:
                yield f"{path}.{key}"
            yield from numbers_without_kind(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from numbers_without_kind(item, f"{path}[{index}]")


def test_every_result_in_the_registry_names_its_kind(tmp_path):
    result = registry(report(tmp_path, two_scenario_run(tmp_path)))
    # Inputs, not results.
    del result["schema"], result["run"]
    for entry in result["bottlenecks"]:
        del entry["weight"]

    assert result["bottlenecks"]
    assert list(numbers_without_kind(result)) == []


def test_metrics_the_browser_did_not_report_are_accepted(tmp_path):
    nothing = dict.fromkeys(page())
    run = write_run(tmp_path / "run", [iteration("t1", request(), page=nothing)])

    assert by_key(report(tmp_path, run))


# --- Docs ---


def test_the_readme_shows_the_three_commands():
    text = (ROOT / "perf" / "README.md").read_text(encoding="utf-8")

    for command in ("report", "compare", "check"):
        assert f"python -m perf.{command}" in text

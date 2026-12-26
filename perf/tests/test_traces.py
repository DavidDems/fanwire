"""Loading, validation, the tree, clocks and exclusive time (PERF-003 criteria 2, 3, 4 and 7).

Expected values are worked out by hand in the comment beside each test.
"""

import json
import re

import pytest
from span_builder import load_one, span, write_spans

# isort: split
from perf.analysis.traces import TraceError, exclusive_ns, load

MS = 1_000_000


def placed(trace, span_id):
    found = trace.spans[span_id]
    return found.start_ns, found.end_ns, found.position


# --- Reading files ---


def test_every_field_of_a_record_is_kept(tmp_path):
    trace = load_one(
        tmp_path,
        span("root", 100, 130),
        span("db", 105, 112, "root", status="error", attributes={"db.query.fingerprint": "f1"}),
    )

    assert trace.trace_id == "t1"
    assert trace.root is trace.spans["root"]
    assert set(trace.spans) == {"root", "db"}
    assert trace.uncorrelated == []
    assert trace.root.parent_id is None
    assert trace.root.status == "ok"
    assert trace.root.position == "measured"
    assert trace.root.children == [trace.spans["db"]]

    db = trace.spans["db"]
    assert (db.span_id, db.parent_id, db.name, db.clock) == ("db", "root", "name of db", "browser")
    assert (db.start_ns, db.end_ns, db.duration_ns) == (105, 112, 7)
    assert (db.status, db.attributes) == ("error", {"db.query.fingerprint": "f1"})
    assert (db.position, db.children) == ("measured", [])


def test_one_trace_per_id_in_id_order_joined_across_files(tmp_path):
    # The browser and the backend write separate files, so one trace may be split between them,
    # and a child may be read before its parent. Span ids only have to be unique in their trace.
    first = write_spans(
        tmp_path / "first.jsonl",
        [span("child", 2, 4, "root", trace="t2"), span("root", 0, 5, trace="t3")],
    )
    second = write_spans(
        tmp_path / "second.jsonl",
        [span("root", 0, 9, trace="t2"), span("root", 0, 7, trace="t1")],
    )

    traces = load([first, second])

    assert [(t.trace_id, t.root.duration_ns, sorted(t.spans)) for t in traces] == [
        ("t1", 7, ["root"]),
        ("t2", 9, ["child", "root"]),
        ("t3", 5, ["root"]),
    ]


def assert_names_file_and_line(error, path, line):
    message = str(error.value)
    assert path.name in message
    # The path is removed first: a temporary directory's name may hold the same number.
    assert re.search(rf"\b{line}\b", message.replace(str(path), "").replace(path.name, ""))


@pytest.mark.parametrize("bad_line", ["not json", '{"trace_id": ', "[]", ""])
def test_a_line_that_is_not_a_json_object_names_the_file_and_line(tmp_path, bad_line):
    good = write_spans(tmp_path / "good.jsonl", [span("root", 0, 9)])
    broken = tmp_path / "broken.jsonl"
    lines = [json.dumps(span(f"s{n}", 0, 1, "root")) for n in range(6)]
    broken.write_text("\n".join([*lines, bad_line]) + "\n", encoding="utf-8")

    with pytest.raises(TraceError) as error:
        load([good, broken])

    # Six good lines come first, so the bad one is line 7.
    assert_names_file_and_line(error, broken, 7)


@pytest.mark.parametrize("key", sorted(span("any", 0, 1)))
def test_a_line_that_lacks_a_key_names_the_file_and_line(tmp_path, key):
    incomplete = span("child", 1, 2, "root")
    del incomplete[key]
    path = write_spans(tmp_path / "broken.jsonl", [span("root", 0, 9), incomplete])

    with pytest.raises(TraceError) as error:
        load([path])

    assert_names_file_and_line(error, path, 2)


@pytest.mark.parametrize(
    "wrong",
    [
        {"surprise": 1},
        {"status": "unset"},
        {"start_ns": 1.5},
        {"end_ns": "2"},
        {"start_ns": True},
        {"attributes": []},
    ],
    ids=["extra key", "unknown status", "float time", "text time", "boolean time", "attributes"],
)
def test_a_record_that_breaks_the_format_names_the_file_and_line(tmp_path, wrong):
    path = write_spans(
        tmp_path / "broken.jsonl", [span("root", 0, 9), {**span("child", 1, 2, "root"), **wrong}]
    )

    with pytest.raises(TraceError) as error:
        load([path])

    assert_names_file_and_line(error, path, 2)


def test_a_trace_error_is_a_value_error():
    assert issubclass(TraceError, ValueError)


# --- Traces that have no usable tree ---


@pytest.mark.parametrize(
    "records",
    [
        pytest.param([span("r1", 0, 9), span("r2", 0, 9)], id="two roots"),
        pytest.param([span("a", 0, 9, "missing")], id="no root"),
        pytest.param(
            [span("root", 0, 9), span("a", 1, 2, "b"), span("b", 1, 2, "a")], id="cycle of two"
        ),
        pytest.param([span("root", 0, 9), span("a", 1, 2, "a")], id="own parent"),
        pytest.param(
            [span("root", 0, 9), span("a", 1, 2, "root"), span("a", 3, 4, "root")],
            id="duplicate span id",
        ),
        pytest.param([span("root", 0, 9), span("a", 5, 4, "root")], id="ends before it starts"),
    ],
)
def test_a_malformed_trace_raises(tmp_path, records):
    with pytest.raises(TraceError):
        load_one(tmp_path, *records)


def test_a_span_id_repeated_in_another_file_is_a_duplicate(tmp_path):
    one = write_spans(tmp_path / "one.jsonl", [span("root", 0, 9), span("a", 1, 2, "root")])
    two = write_spans(tmp_path / "two.jsonl", [span("a", 1, 2, "root")])

    with pytest.raises(TraceError):
        load([one, two])


def test_an_orphan_and_everything_under_it_is_uncorrelated(tmp_path):
    # "z" names a parent that was never recorded; "m" and "c" hang below it.
    trace = load_one(
        tmp_path,
        span("root", 0, 10),
        span("ok", 1, 3, "root"),
        span("z", 4, 9, "missing"),
        span("m", 5, 8, "z"),
        span("c", 6, 7, "m"),
    )

    assert trace.uncorrelated == ["c", "m", "z"]
    assert set(trace.spans) == {"root", "ok"}
    assert [child.span_id for child in trace.root.children] == ["ok"]
    # 10 - 2 for "ok"; the orphan's 5 are not subtracted.
    assert exclusive_ns(trace.root) == 8


def test_what_was_left_out_can_still_be_described(tmp_path):
    # A report names what it could not place, so the spans stay reachable with their own times.
    trace = load_one(
        tmp_path,
        span("root", 0, 10),
        span("lost", 4, 9, "missing"),
        span("api", 700, 711, "root", clock="backend"),
    )

    assert trace.uncorrelated == ["api", "lost"]
    assert {i: s.duration_ns for i, s in trace.uncorrelated_spans.items()} == {"api": 11, "lost": 5}
    assert trace.uncorrelated_spans["lost"].name == "name of lost"


# --- Exclusive time ---


def test_children_that_overlap_are_subtracted_once(tmp_path):
    # a = 10..50 and b = 40..80 overlap by 10 ms. Union = 10..80 = 70 ms; 100 - 70 = 30 ms.
    trace = load_one(
        tmp_path,
        span("root", 0, 100 * MS),
        span("a", 10 * MS, 50 * MS, "root"),
        span("b", 40 * MS, 80 * MS, "root"),
    )

    assert exclusive_ns(trace.root) == 30 * MS
    assert exclusive_ns(trace.spans["a"]) == 40 * MS


def test_a_child_inside_another_child_does_not_shorten_the_union(tmp_path):
    # a = 1..9 contains b = 2..4, and c = 8..10 overlaps a. Union = 1..10 = 9; 12 - 9 = 3.
    trace = load_one(
        tmp_path,
        span("root", 0, 12),
        span("a", 1, 9, "root"),
        span("b", 2, 4, "root"),
        span("c", 8, 10, "root"),
    )

    assert exclusive_ns(trace.root) == 3


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        (17, 26, 7),  # 10..20 loses 17..20 = 3
        (4, 12, 8),  # loses 10..12 = 2
        (5, 25, 0),  # covers all of 10..20
        (22, 30, 10),  # starts after the parent ended: loses nothing
        (2, 9, 10),  # ended before the parent began: loses nothing
        (15, 15, 10),  # zero length: loses nothing
    ],
)
def test_a_child_is_clipped_to_its_parent(tmp_path, start, end, expected):
    trace = load_one(tmp_path, span("root", 10, 20), span("a", start, end, "root"))

    assert exclusive_ns(trace.root) == expected
    # The clipping is of the subtraction, not of the child's own record.
    assert trace.spans["a"].duration_ns == end - start


def test_only_direct_children_are_subtracted(tmp_path):
    # root 0..20 loses a (2..12 = 10) = 10; a loses b (3..7 = 4) = 6; b keeps its 4.
    trace = load_one(tmp_path, span("root", 0, 20), span("a", 2, 12, "root"), span("b", 3, 7, "a"))

    assert [exclusive_ns(trace.spans[i]) for i in ("root", "a", "b")] == [10, 6, 4]


# --- Two clocks ---


def test_a_child_on_another_clock_is_centred_with_its_descendants(tmp_path):
    # api lasts 5 in a parent of 10: slack 5, floor(5 / 2) = 2, so it sits at 102..107.
    # That is an offset of 102 - 9000 = -8898, so db 9001..9003 moves to 103..105.
    trace = load_one(
        tmp_path,
        span("root", 100, 110),
        span("api", 9000, 9005, "root", clock="backend"),
        span("db", 9001, 9003, "api", clock="backend"),
    )

    assert placed(trace, "root") == (100, 110, "measured")
    assert placed(trace, "api") == (102, 107, "estimated")
    assert placed(trace, "db") == (103, 105, "estimated")
    assert trace.spans["api"].duration_ns == 5
    assert trace.uncorrelated == []
    assert [exclusive_ns(trace.spans[i]) for i in ("root", "api", "db")] == [5, 3, 2]


def test_a_third_clock_is_centred_in_the_estimated_position(tmp_path):
    # api lasts 6 in 0..20: slack 14, half 7, so 7..13.
    # pg lasts 2 in 7..13: slack 4, half 2, so 9..11.
    trace = load_one(
        tmp_path,
        span("root", 0, 20),
        span("api", 500, 506, "root", clock="backend"),
        span("pg", 80, 82, "api", clock="postgres"),
    )

    assert placed(trace, "api") == (7, 13, "estimated")
    assert placed(trace, "pg") == (9, 11, "estimated")


def test_a_child_on_another_clock_as_long_as_its_parent_still_fits(tmp_path):
    trace = load_one(tmp_path, span("root", 3, 13), span("api", 70, 80, "root", clock="backend"))

    assert placed(trace, "api") == (3, 13, "estimated")
    assert trace.uncorrelated == []


def test_a_child_longer_than_its_parent_on_another_clock_is_uncorrelated(tmp_path):
    # api lasts 11 in a parent of 10. It has no position, so neither has db below it.
    trace = load_one(
        tmp_path,
        span("root", 0, 10),
        span("api", 0, 11, "root", clock="backend"),
        span("db", 1, 2, "api", clock="backend"),
    )

    assert trace.uncorrelated == ["api", "db"]
    assert set(trace.spans) == {"root"}
    assert trace.root.children == []
    assert exclusive_ns(trace.root) == 10


def test_a_child_longer_than_its_parent_on_the_same_clock_is_measured(tmp_path):
    trace = load_one(tmp_path, span("root", 0, 10), span("task", 4, 30, "root"))

    assert placed(trace, "task") == (4, 30, "measured")
    assert trace.uncorrelated == []


def test_centring_is_exact_at_epoch_nanoseconds(tmp_path):
    # Slack 9 - 2 = 7, half 3, so base + 1 + 3. A float cannot hold these odd values.
    base = 1_766_700_000_000_000_000
    trace = load_one(
        tmp_path,
        span("root", base + 1, base + 10),
        span("api", base + 501, base + 503, "root", clock="backend"),
    )

    assert placed(trace, "api") == (base + 4, base + 6, "estimated")

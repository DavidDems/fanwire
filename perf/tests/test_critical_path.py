"""The critical path and the root's unaccounted time (PERF-003 criteria 5, 6 and 8).

The rule: walk back from the root's end. The span to blame at any instant is the running child that
finished last, then that child's own child, and so on; time that no child covers is the parent's.
"Finished last" is the recorded end, before clipping. Equal ends go to the smaller span id.
Expected values are worked out by hand in the comment beside each test.
"""

import itertools
import random
from collections import Counter

import pytest
from span_builder import load_all, load_one, span

# isort: split
from perf.analysis.critical_path import critical_path, unaccounted_ns
from perf.analysis.traces import exclusive_ns


def path_of(trace):
    return [(s.span_id, s.start_ns, s.end_ns) for s in critical_path(trace)]


# --- Known answers ---


def test_a_single_span_is_the_whole_path(tmp_path):
    trace = load_one(tmp_path, span("root", 5, 15))

    assert path_of(trace) == [("root", 5, 15)]


def test_nested_spans(tmp_path):
    # root 0..10 > a 2..8 > b 3..5: each span is blamed where nothing deeper runs.
    trace = load_one(tmp_path, span("root", 0, 10), span("a", 2, 8, "root"), span("b", 3, 5, "a"))

    assert path_of(trace) == [
        ("root", 0, 2),
        ("a", 2, 3),
        ("b", 3, 5),
        ("a", 5, 8),
        ("root", 8, 10),
    ]


def test_sequential_siblings(tmp_path):
    trace = load_one(
        tmp_path, span("root", 0, 10), span("a", 0, 4, "root"), span("b", 4, 10, "root")
    )

    assert path_of(trace) == [("a", 0, 4), ("b", 4, 10)]


def test_only_the_later_finishing_of_two_concurrent_siblings_is_on_the_path(tmp_path):
    # Both run in 4..6, and b finishes last, so b has all of 4..9 and a only 1..4.
    trace = load_one(
        tmp_path, span("root", 0, 10), span("a", 1, 6, "root"), span("b", 4, 9, "root")
    )

    assert path_of(trace) == [("root", 0, 1), ("a", 1, 4), ("b", 4, 9), ("root", 9, 10)]


def test_a_sibling_that_runs_wholly_inside_a_longer_one_is_not_on_the_path(tmp_path):
    trace = load_one(
        tmp_path, span("root", 0, 10), span("a", 3, 5, "root"), span("b", 1, 9, "root")
    )

    assert path_of(trace) == [("root", 0, 1), ("b", 1, 9), ("root", 9, 10)]


def test_a_gap_between_siblings_belongs_to_the_parent(tmp_path):
    trace = load_one(
        tmp_path, span("root", 0, 10), span("a", 0, 3, "root"), span("b", 6, 10, "root")
    )

    assert path_of(trace) == [("a", 0, 3), ("root", 3, 6), ("b", 6, 10)]


def test_zero_length_spans_are_not_on_the_path_and_do_not_split_it(tmp_path):
    # z1 is in the middle, z2 at the root's end, z3 at its start: none takes any time.
    trace = load_one(
        tmp_path,
        span("root", 0, 10),
        span("z1", 5, 5, "root"),
        span("z2", 10, 10, "root"),
        span("z3", 0, 0, "root"),
    )

    assert path_of(trace) == [("root", 0, 10)]


def test_a_zero_length_root_has_a_path_of_no_time(tmp_path):
    trace = load_one(tmp_path, span("root", 7, 7), span("a", 7, 7, "root"))

    assert sum(end - start for _, start, end in path_of(trace)) == 0
    assert unaccounted_ns(trace) == 0


@pytest.mark.parametrize("reverse", [False, True], ids=["written first", "written last"])
@pytest.mark.parametrize(
    ("a_start", "b_start", "expected"),
    [
        # a and b both end at 8, so a is blamed from 8 back to its start.
        (2, 4, [("root", 0, 2), ("a", 2, 8), ("root", 8, 10)]),
        # a starts at 4, and before that only b was running.
        (4, 2, [("root", 0, 2), ("b", 2, 4), ("a", 4, 8), ("root", 8, 10)]),
    ],
)
def test_two_spans_that_end_together_go_to_the_smaller_span_id(
    tmp_path, a_start, b_start, expected, reverse
):
    records = [
        span("root", 0, 10),
        span("a", a_start, 8, "root"),
        span("b", b_start, 8, "root"),
    ]
    if reverse:
        records.reverse()

    assert path_of(load_one(tmp_path, *records)) == expected


# --- Edges of the rule ---


def test_a_child_that_outlives_its_parent_is_clipped(tmp_path):
    # a runs to 14 but its parent ends at 10. b runs to 13 but its parent a is cut at 10.
    trace = load_one(tmp_path, span("root", 0, 10), span("a", 6, 14, "root"), span("b", 8, 13, "a"))

    assert path_of(trace) == [("root", 0, 6), ("a", 6, 8), ("b", 8, 10)]


def test_a_grandchild_outside_its_own_parent_is_clipped_to_it(tmp_path):
    # b is a's child and runs 3..9, but a ended at 5, so 5..10 is the root's.
    trace = load_one(tmp_path, span("root", 0, 10), span("a", 1, 5, "root"), span("b", 3, 9, "a"))

    assert path_of(trace) == [("root", 0, 1), ("a", 1, 3), ("b", 3, 5), ("root", 5, 10)]


def test_a_child_that_began_before_its_parent_is_clipped(tmp_path):
    # b is a's child and runs 1..6, but a began at 3, so 0..3 is the root's.
    trace = load_one(tmp_path, span("root", 0, 10), span("a", 3, 8, "root"), span("b", 1, 6, "a"))

    assert path_of(trace) == [("root", 0, 3), ("b", 3, 6), ("a", 6, 8), ("root", 8, 10)]


def test_a_child_that_runs_after_its_parent_ended_is_not_on_the_path(tmp_path):
    trace = load_one(
        tmp_path, span("root", 0, 10), span("a", 2, 4, "root"), span("late", 12, 15, "root")
    )

    assert path_of(trace) == [("root", 0, 2), ("a", 2, 4), ("root", 4, 10)]


def test_of_two_children_that_outlive_the_parent_the_one_that_finished_last_is_blamed(tmp_path):
    # Clipped, both end at 10. Recorded, b ended at 12 and a at 11, so this is not a tie: b wins.
    trace = load_one(
        tmp_path, span("root", 0, 10), span("a", 2, 11, "root"), span("b", 4, 12, "root")
    )

    assert path_of(trace) == [("root", 0, 2), ("a", 2, 4), ("b", 4, 10)]


def test_of_two_children_still_running_when_the_next_began_the_later_finisher_is_blamed(tmp_path):
    # c has 6..10. At 6 both a (to 7) and b (to 9) were running; b finished later, so b has 2..6.
    trace = load_one(
        tmp_path,
        span("root", 0, 10),
        span("a", 1, 7, "root"),
        span("b", 2, 9, "root"),
        span("c", 6, 10, "root"),
    )

    assert path_of(trace) == [("root", 0, 1), ("a", 1, 2), ("b", 2, 6), ("c", 6, 10)]


def test_a_child_on_another_clock_is_on_the_path_at_its_estimated_position(tmp_path):
    # api lasts 4 in 0..10: slack 6, half 3, so 3..7. db starts 1 into it and lasts 2: 4..6.
    trace = load_one(
        tmp_path,
        span("root", 0, 10),
        span("api", 900, 904, "root", clock="backend"),
        span("db", 901, 903, "api", clock="backend"),
    )

    assert path_of(trace) == [
        ("root", 0, 3),
        ("api", 3, 4),
        ("db", 4, 6),
        ("api", 6, 7),
        ("root", 7, 10),
    ]


def test_uncorrelated_spans_are_not_on_the_path(tmp_path):
    # api is longer than the root on another clock, and lost has no parent on record.
    trace = load_one(
        tmp_path,
        span("root", 0, 10),
        span("api", 0, 11, "root", clock="backend"),
        span("lost", 2, 9, "missing"),
    )

    assert path_of(trace) == [("root", 0, 10)]


def test_the_path_is_exact_at_epoch_nanoseconds(tmp_path):
    base = 1_766_700_000_000_000_001
    trace = load_one(tmp_path, span("root", base, base + 9), span("a", base + 2, base + 5, "root"))

    assert path_of(trace) == [
        ("root", base, base + 2),
        ("a", base + 2, base + 5),
        ("root", base + 5, base + 9),
    ]


# --- Unaccounted time ---


def test_unaccounted_is_the_root_time_that_no_child_covers(tmp_path):
    # Children cover 2..6 and 5..8, a union of 6, and late covers nothing. 10 - 6 = 4.
    # The gap that a leaves around b is a's own time, not unaccounted.
    trace = load_one(
        tmp_path,
        span("root", 0, 10),
        span("a", 2, 6, "root"),
        span("b", 3, 4, "a"),
        span("c", 5, 8, "root"),
        span("late", 11, 14, "root"),
    )

    assert unaccounted_ns(trace) == 4


def test_a_root_covered_by_its_children_has_nothing_unaccounted(tmp_path):
    trace = load_one(
        tmp_path, span("root", 0, 10), span("a", 0, 6, "root"), span("b", 6, 12, "root")
    )

    assert unaccounted_ns(trace) == 0


def test_time_of_an_uncorrelated_child_stays_unaccounted(tmp_path):
    # Only ok (1..3) is placed: 10 - 2 = 8.
    trace = load_one(
        tmp_path,
        span("root", 0, 10),
        span("ok", 1, 3, "root"),
        span("api", 0, 11, "root", clock="backend"),
    )

    assert unaccounted_ns(trace) == 8


# --- Random traces against an instant-by-instant oracle ---

TRACES = 500


def random_records(rng, trace_id):
    """One random trace on one clock. Few distinct instants, so that ties and overlaps are common.

    Ids are dealt at random: neither creation order nor depth may stand in for the id order.
    """
    ids = rng.sample("abcdefghijklmnop", rng.randint(1, 11))
    root_start = rng.randint(0, 5)
    records = [span(ids[0], root_start, root_start + rng.randint(1, 24), trace=trace_id)]
    for span_id in ids[1:]:
        parent = rng.choice(records)
        start = rng.randint(max(0, parent["start_ns"] - 2), parent["end_ns"] + 2)
        # The last choice ends with another span, which makes ties between siblings common.
        shared_end = max(start, rng.choice(records)["end_ns"])
        end = rng.choice([start, start + rng.randint(1, 4), start + rng.randint(1, 14), shared_end])
        records.append(span(span_id, start, end, parent["span_id"], trace=trace_id))
    return records


def runs_at(record, instant):
    return record["start_ns"] <= instant < record["end_ns"]


def blamed_at(records, instant):
    """The oracle: who is blamed for [instant, instant + 1), read straight off the raw records."""
    blamed = records[0]
    while True:
        running = [
            r for r in records if r["parent_id"] == blamed["span_id"] and runs_at(r, instant)
        ]
        if not running:
            return blamed["span_id"]
        last_end = max(r["end_ns"] for r in running)
        blamed = min((r for r in running if r["end_ns"] == last_end), key=lambda r: r["span_id"])


def oracle_path(records):
    """The blamed span of every instant, with equal neighbours joined."""
    segments = []
    for instant in range(records[0]["start_ns"], records[0]["end_ns"]):
        span_id = blamed_at(records, instant)
        if segments and segments[-1][0] == span_id:
            segments[-1] = (span_id, segments[-1][1], instant + 1)
        else:
            segments.append((span_id, instant, instant + 1))
    return segments


def oracle_exclusive(records, record):
    children = [r for r in records if r["parent_id"] == record["span_id"]]
    instants = range(record["start_ns"], record["end_ns"])
    return sum(not any(runs_at(child, instant) for child in children) for instant in instants)


def shapes(records):
    """Which of the shapes the property must cover occur in this trace."""
    by_id = {r["span_id"]: r for r in records}
    found = set()
    for r in records[1:]:
        parent = by_id[r["parent_id"]]
        siblings = [s for s in records if s["parent_id"] == r["parent_id"] and s is not r]
        if parent["parent_id"] is not None:
            found.add("nested")
        if r["start_ns"] == r["end_ns"]:
            found.add("zero length")
        if r["end_ns"] > parent["end_ns"]:
            found.add("outlives parent")
        if r["start_ns"] > parent["end_ns"]:
            found.add("after parent")
        for s in siblings:
            if s["start_ns"] < r["end_ns"] and r["start_ns"] < s["end_ns"]:
                found.add("concurrent")
                if s["end_ns"] == r["end_ns"]:
                    found.add("tied end")
    if 0 < oracle_exclusive(records, records[0]) < records[0]["end_ns"] - records[0]["start_ns"]:
        found.add("gap")
    return found


def test_random_traces_match_the_oracle_and_add_up(tmp_path):
    rng = random.Random(20261226)
    raw = {f"t{n:03d}": random_records(rng, f"t{n:03d}") for n in range(TRACES)}
    lines = [record for records in raw.values() for record in records]
    rng.shuffle(lines)

    traces = load_all(tmp_path, lines)

    assert [trace.trace_id for trace in traces] == sorted(raw)
    for trace in traces:
        records = raw[trace.trace_id]
        path = path_of(trace)

        # The invariants: ordered, never overlapping, and exactly the root's duration in total.
        assert all(start < end for _, start, end in path), records
        assert all(one[2] <= two[1] for one, two in itertools.pairwise(path)), records
        assert sum(end - start for _, start, end in path) == trace.root.duration_ns, records

        assert path == oracle_path(records), records
        assert unaccounted_ns(trace) == oracle_exclusive(records, records[0]), records
        for record in records:
            measured = exclusive_ns(trace.spans[record["span_id"]])
            assert measured == oracle_exclusive(records, record), (record["span_id"], records)


def test_the_random_traces_cover_every_shape():
    rng = random.Random(20261226)
    seen = Counter(
        shape for n in range(TRACES) for shape in shapes(random_records(rng, f"t{n:03d}"))
    )

    expected = {
        "nested",
        "concurrent",
        "tied end",
        "gap",
        "zero length",
        "outlives parent",
        "after parent",
    }
    assert set(seen) == expected
    assert min(seen.values()) >= 50, seen

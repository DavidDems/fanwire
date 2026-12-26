"""Statistics over the traces of one scenario (PERF-003 criteria 9 to 12).

Nearest rank: the p-th percentile of n sorted samples is sample number ceil(p * n / 100), counted
from 1. It is always one of the samples. Expected values are worked out by hand beside each test.
"""

import itertools
import json

import pytest
from span_builder import load_all, span, write_spans

# isort: split
from perf.analysis.aggregate import aggregate, to_json
from perf.analysis.traces import load


def aggregate_of(tmp_path, durations):
    """`durations` maps a trace id to the duration of its root."""
    records = [span("root", 100, 100 + d, trace=trace_id) for trace_id, d in durations.items()]
    return aggregate(load_all(tmp_path, records))


def numbered(count):
    """Traces t001.. lasting 1..count in an order that is neither the ids' nor its reverse.

    7 shares no factor with the counts used, so 7 * n mod count takes every value once.
    """
    return {f"t{n:03d}": 7 * n % count + 1 for n in range(1, count + 1)}


def trace_lasting(durations, duration):
    (trace_id,) = [t for t, d in durations.items() if d == duration]
    return trace_id


def query(span_id, start, end, fingerprint, parent="root", **kwargs):
    attributes = {"db.query.fingerprint": fingerprint}
    return span(span_id, start, end, parent, attributes=attributes, **kwargs)


# --- Percentiles ---


def test_an_even_count_takes_the_lower_middle_sample_and_never_averages(tmp_path):
    # Sorted 10, 20, 40, 100. Median rank ceil(50 * 4 / 100) = 2, so 20 and not (20 + 40) / 2.
    result = aggregate_of(tmp_path, {"t1": 100, "t2": 20, "t3": 10, "t4": 40})

    assert result["count"] == 4
    assert result["duration_ns"] == {"min": 10, "median": 20, "p95": None, "max": 100}
    assert result["typical"] == "t2"
    assert result["slow"] == "t1"


def test_an_odd_count_takes_the_middle_sample(tmp_path):
    # Sorted 5, 6, 30. Rank ceil(1.5) = 2, so 6.
    result = aggregate_of(tmp_path, {"t1": 30, "t2": 5, "t3": 6})

    assert result["duration_ns"]["median"] == 6
    assert result["typical"] == "t3"


def test_one_trace_is_both_typical_and_slow(tmp_path):
    result = aggregate_of(tmp_path, {"only": 8})

    assert result["count"] == 1
    assert result["duration_ns"] == {"min": 8, "median": 8, "p95": None, "max": 8}
    assert (result["typical"], result["slow"]) == ("only", "only")


def test_below_20_samples_p95_is_null_with_a_reason_and_slow_is_the_maximum(tmp_path):
    # 1..19: median rank ceil(9.5) = 10.
    durations = numbered(19)
    result = aggregate_of(tmp_path, durations)

    assert result["duration_ns"] == {"min": 1, "median": 10, "p95": None, "max": 19}
    assert isinstance(result["p95_reason"], str)
    assert result["p95_reason"].strip()
    assert result["typical"] == trace_lasting(durations, 10)
    assert result["slow"] == trace_lasting(durations, 19)


@pytest.mark.parametrize(
    ("count", "median", "p95"),
    [
        (20, 10, 19),  # ceil(10) = 10, ceil(19) = 19
        (22, 11, 21),  # ceil(11) = 11, ceil(20.9) = 21
        (41, 21, 39),  # ceil(20.5) = 21, ceil(38.95) = 39
        (100, 50, 95),  # ceil(50) = 50, ceil(95) = 95
    ],
)
def test_from_20_samples_p95_is_the_nearest_rank_and_slow_is_that_trace(
    tmp_path, count, median, p95
):
    durations = numbered(count)
    result = aggregate_of(tmp_path, durations)

    assert result["count"] == count
    assert result["duration_ns"] == {"min": 1, "median": median, "p95": p95, "max": count}
    assert result["p95_reason"] is None
    assert result["typical"] == trace_lasting(durations, median)
    assert result["slow"] == trace_lasting(durations, p95)


def test_traces_that_last_equally_long_are_chosen_by_the_smaller_trace_id(tmp_path):
    # Sorted 5, 5, 9, 9. Rank 2 is 5, held by t2 and t4; the maximum 9 is held by t1 and t3.
    result = aggregate_of(tmp_path, {"t4": 5, "t3": 9, "t2": 5, "t1": 9})

    assert (result["typical"], result["slow"]) == ("t2", "t1")


def test_durations_stay_exact_integers(tmp_path):
    # 2 ** 53 + 1 is the first integer that a float cannot hold.
    exact = 2**53 + 1
    result = aggregate_of(tmp_path, {"t1": exact})

    assert set(result["duration_ns"].values()) == {exact, None}
    assert type(result["duration_ns"]["median"]) is int


def test_no_traces_is_an_error_and_not_a_zero():
    with pytest.raises(ValueError):
        aggregate([])


# --- Repeated statements ---


def test_a_statement_run_five_times_is_listed_with_its_count_and_total_time(tmp_path):
    # n+1 runs for 1 + 2 + 3 + 4 + 5 = 15. "once" is not repeated, and other spans have no statement.
    records = [span("root", 0, 100), span("plain", 90, 95, "root")]
    records += [query(f"q{n}", 10 * n, 10 * n + n, "n+1") for n in range(1, 6)]
    records += [query("single", 80, 88, "once")]

    result = aggregate(load_all(tmp_path, records))

    expected = [{"fingerprint": "n+1", "count": 5, "total_ns": 15}]
    assert result["repeated_statements"] == {"typical": expected, "slow": expected}


def test_repeated_statements_are_found_at_any_depth_and_each_run_counts_in_full(tmp_path):
    # q1 2..6 and q2 4..9 overlap. Their time is 4 + 5 = 9, not the 7 that the union covers.
    records = [
        span("root", 0, 20),
        span("api", 1, 15, "root"),
        query("q1", 2, 6, "f", "api"),
        query("q2", 4, 9, "f", "api"),
    ]

    result = aggregate(load_all(tmp_path, records))

    expected = [{"fingerprint": "f", "count": 2, "total_ns": 9}]
    assert result["repeated_statements"]["typical"] == expected


def test_repeated_statements_are_ordered_by_total_time_then_fingerprint(tmp_path):
    # b: 1 + 1 = 2. c: 3 + 3 = 6. a: 1 + 1 = 2.
    records = [span("root", 0, 50)]
    for n, (fingerprint, length) in enumerate([("b", 1), ("c", 3), ("a", 1)] * 2):
        records.append(query(f"q{n}", 5 * n, 5 * n + length, fingerprint))

    result = aggregate(load_all(tmp_path, records))

    assert result["repeated_statements"]["typical"] == [
        {"fingerprint": "c", "count": 2, "total_ns": 6},
        {"fingerprint": "a", "count": 2, "total_ns": 2},
        {"fingerprint": "b", "count": 2, "total_ns": 2},
    ]


def test_repeated_statements_come_from_the_named_traces_only(tmp_path):
    # Sorted 10, 20, 30: t2 is typical, t3 is slow, and t1's repeats belong to neither.
    records = []
    for trace_id, duration, runs in [("t1", 10, 4), ("t2", 20, 2), ("t3", 30, 3)]:
        records.append(span("root", 0, duration, trace=trace_id))
        records += [query(f"q{n}", n, n + 1, "f", trace=trace_id) for n in range(runs)]

    result = aggregate(load_all(tmp_path, records))

    assert (result["typical"], result["slow"]) == ("t2", "t3")
    assert result["repeated_statements"] == {
        "typical": [{"fingerprint": "f", "count": 2, "total_ns": 2}],
        "slow": [{"fingerprint": "f", "count": 3, "total_ns": 3}],
    }


def test_uncorrelated_spans_count_towards_no_statement(tmp_path):
    # Two runs are placed (1 + 1 = 2). The third is an orphan.
    records = [
        span("root", 0, 20),
        query("q1", 1, 2, "f"),
        query("q2", 3, 4, "f"),
        query("q3", 5, 9, "f", "missing"),
    ]

    result = aggregate(load_all(tmp_path, records))

    expected = [{"fingerprint": "f", "count": 2, "total_ns": 2}]
    assert result["repeated_statements"]["typical"] == expected


# --- Canonical output ---


def test_the_same_files_in_any_order_give_byte_identical_json(tmp_path):
    # Every trace is split between files, and there are ties on duration, end time and total time.
    contents = {
        "a.jsonl": [span("root", 0, 20, trace="t1"), query("q1", 1, 3, "g", trace="t2")],
        "b.jsonl": [span("root", 5, 25, trace="t2"), query("q1", 2, 4, "f", trace="t1")],
        "c.jsonl": [query("q2", 5, 7, "f", trace="t1"), query("q2", 9, 11, "g", trace="t2")],
        "d.jsonl": [query("q3", 6, 8, "e", trace="t1"), query("q4", 9, 11, "e", trace="t1")],
    }
    paths = [write_spans(tmp_path / name, records) for name, records in contents.items()]

    outputs = {
        to_json(aggregate(load(order))).encode("utf-8") for order in itertools.permutations(paths)
    }

    assert len(outputs) == 1
    # t1 and t2 both last 20, so t1 is named; its f and e runs total 4 each, so e comes first.
    result = json.loads(outputs.pop())
    assert (result["typical"], result["slow"]) == ("t1", "t1")
    assert [s["fingerprint"] for s in result["repeated_statements"]["slow"]] == ["e", "f"]


def test_to_json_does_not_depend_on_key_order():
    one = to_json({"b": 1, "a": {"d": None, "c": [2, 1]}})
    two = to_json({"a": {"c": [2, 1], "d": None}, "b": 1})

    assert one == two
    assert json.loads(one) == {"a": {"c": [2, 1], "d": None}, "b": 1}


def test_the_result_survives_a_json_round_trip(tmp_path):
    result = aggregate_of(tmp_path, numbered(20))

    assert json.loads(to_json(result)) == result

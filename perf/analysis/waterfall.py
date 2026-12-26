"""Draws one iteration as text."""

from collections.abc import Mapping

from perf.analysis.evidence import Request, Sample
from perf.analysis.metrics import fingerprint, show
from perf.analysis.sql import shorten, without_literals
from perf.analysis.traces import Span, walk

BAR_WIDTH = 40


def waterfall(scenario_id: str, commit: str, sample: Sample) -> str:
    root = sample.trace.root
    requests = {request.span_id: request for request in sample.requests}
    lines = [
        f"{scenario_id} at commit {commit}",
        (
            f"Trace {sample.trace.trace_id}, {show(root.duration_ns / 1e6)} ms: "
            "the completed iteration with the median duration."
        ),
        "",
        "Each line is one step, below and to the right of the step that started it. Times are in",
        "milliseconds, and the start counts from the start of the iteration. Every time taken is",
        "measured. The kind is that of the start: the browser and the backend have different",
        "clocks, so a backend step's start is estimated by placing it in the middle of its request.",
        "The bars show the iteration only: a step that outlasts it is cut off at the right edge.",
        "",
        f"{'start':>10} {'time':>10}  {'kind':<9}  |{'':{BAR_WIDTH}}|  step",
    ]
    for depth, span in walk(root):
        lines.append(
            f"{_ms(span.start_ns - root.start_ns)} {_ms(span.duration_ns)}  {span.position:<9}  "
            f"|{_bar(span, root)}|  {'  ' * depth}{_label(span, root, requests)}"
        )
    if sample.trace.uncorrelated_spans:
        lines += ["", "Steps whose place is unknown (uncorrelated); no total includes them:"]
        lines += [
            f"{'':>10} {_ms(span.duration_ns)}  {_label(span, root, requests)}"
            for span in sample.trace.uncorrelated_spans.values()
        ]
    return "\n".join(lines) + "\n"


def _ms(nanoseconds: int) -> str:
    return f"{nanoseconds / 1e6:10.2f}"


def _bar(span: Span, root: Span) -> str:
    length = max(root.duration_ns, 1)
    first = min((span.start_ns - root.start_ns) * BAR_WIDTH // length, BAR_WIDTH - 1)
    last = min((span.end_ns - root.start_ns) * BAR_WIDTH // length, BAR_WIDTH)
    first = max(first, 0)
    return (" " * first + "#" * max(last - first, 1)).ljust(BAR_WIDTH)


def _label(span: Span, root: Span, requests: Mapping[str, Request]) -> str:
    if span is root:
        return "the whole iteration"
    if request := requests.get(span.span_id):
        note = "" if request.measured else " (before the measurement)"
        return f"request {request.method} {request.route}{note}"
    # A runner span's own name could hold a raw URL.
    if span.clock == "runner":
        return "runner step"
    statement = fingerprint(span)
    if statement is None:
        return span.name
    text = without_literals(span.attributes.get("db.query.text", ""))
    return f"{span.name} {statement} {shorten(text, 100)}"

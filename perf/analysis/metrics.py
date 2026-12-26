"""The values that budgets and comparisons are about, read from completed iterations."""

from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from statistics import median_low

from perf.analysis.evidence import Number, Request, Sample
from perf.analysis.traces import Span, walk

TIMING = "duration_ms"


def fingerprint(span: Span) -> str | None:
    """The fingerprint of a database statement; None for every other span."""
    return span.attributes.get("db.query.fingerprint")


def statements(sample: Sample, request: Request) -> Counter[str] | None:
    """How often each statement ran for the request, or None when that is not known."""
    span = sample.trace.spans[request.span_id]
    # Without backend spans the request was not traced. A span without a place in the tree could
    # be a statement of any request.
    if not span.children or sample.trace.uncorrelated:
        return None
    found = (fingerprint(below) for _, below in walk(span))
    return Counter(item for item in found if item is not None)


def _statement_count(sample: Sample, request: Request) -> int | None:
    counted = statements(sample, request)
    return None if counted is None else counted.total()


OF_REQUEST: dict[str, Callable[[Sample, Request], Number | None]] = {
    "statements": _statement_count,
    "response_bytes": lambda _, request: request.response_bytes,
    TIMING: lambda _, request: request.duration_ms,
}
OF_ITERATION: dict[str, Callable[[Sample], Number | None]] = {
    "js_bytes": lambda sample: sample.page.js_bytes if sample.page else None,
    TIMING: lambda sample: sample.duration_ms,
}


def values(samples: Iterable[Sample], metric: str, route: str | None) -> list[Number | None]:
    """One value per measured request for the route, or per iteration when the route is None."""
    if route is None:
        return [OF_ITERATION[metric](sample) for sample in samples]
    return [
        OF_REQUEST[metric](sample, request)
        for sample in samples
        for request in sample.measured_requests
        if request.route == route
    ]


def judged(metric: str, found: Sequence[Number | None]) -> Number | None:
    """The largest count or the median timing. None when any value is missing."""
    known = [value for value in found if value is not None]
    if not known or len(known) < len(found):
        return None
    # Not the median of a count: a statement that runs only for some feeds would be hidden.
    return median_low(known) if metric == TIMING else max(known)


def routes(samples: Iterable[Sample]) -> list[str]:
    return sorted({request.route for sample in samples for request in sample.measured_requests})


def show(value: Number, digits: int = 2) -> str:
    """The number without needless zeros and without separators."""
    # `or 0` turns -0.0 into 0.
    rounded = round(value, digits) or 0
    return str(int(rounded)) if rounded == int(rounded) else str(rounded)

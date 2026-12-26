"""Which span to blame for each moment of a trace."""

from operator import attrgetter
from typing import NamedTuple

from perf.analysis.traces import Trace, exclusive_ns


class Segment(NamedTuple):
    span_id: str
    start_ns: int
    end_ns: int


def critical_path(trace: Trace) -> list[Segment]:
    """Segments in time order that never overlap and add up to exactly the root's duration.

    A moment belongs to the running child that finished last, then to that child's own child, and
    so on. Time that no child covers belongs to the parent.
    """
    segments = []
    windows = [(trace.root, trace.root.start_ns, trace.root.end_ns)]
    while windows:
        span, window_start, unblamed_to = windows.pop()
        # Walk back from the window's end. The recorded end is compared, not the clipped one: of
        # two children cut off by the parent's end, the one that ran on longest is to blame.
        # Equal ends go to the smaller span id, so that the result is stable.
        for child in sorted(span.children, key=lambda child: (-child.end_ns, child.span_id)):
            start = max(child.start_ns, window_start)
            end = min(child.end_ns, unblamed_to)
            if start >= end:
                continue
            if end < unblamed_to:
                segments.append(Segment(span.span_id, end, unblamed_to))
            windows.append((child, start, end))
            unblamed_to = start
        if window_start < unblamed_to:
            segments.append(Segment(span.span_id, window_start, unblamed_to))
    return sorted(segments, key=attrgetter("start_ns"))


def unaccounted_ns(trace: Trace) -> int:
    """The root's time that no child covers."""
    return exclusive_ns(trace.root)

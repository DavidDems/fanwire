"""No garbage collection while the Api Lambda imports the app (perf: shorter cold starts).

The imports create hundreds of thousands of objects that live as long as the container. The
collector walked them about 140 times while they were being made.
"""

from __future__ import annotations

import gc
import os
from collections.abc import Iterator
from contextlib import contextmanager


@contextmanager
def collector_paused() -> Iterator[None]:
    """Pauses the collector for app.main's imports, on Lambda only. It is on again when the
    block ends, also when an import fails.

    What was imported is frozen first. Without that the postponed walk runs inside the first
    request, where Lambda gives the function a fraction of a processor. Everything created
    afterwards is collected as usual."""
    if not os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
        yield
        return
    gc.disable()
    try:
        yield
        gc.freeze()
    finally:
        gc.enable()

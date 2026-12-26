"""python -m perf.live_probe <url>: what the first visitor after a quiet time waits for.

Reads one public address a few times in a row. The first call may start new containers and the
next ones reuse them, so the difference is the cold start. It sends no account, reads nothing
private, and is not a load test: perf-publish.yml runs it once a day.
Exit code 0: written. 1: a call failed, and nothing was written.
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from statistics import median


class ProbeError(Exception):
    """The site did not answer as it should, so there is no time to record."""


def probe(url: str, calls: int = 3) -> dict[str, str | int]:
    at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    first, *following = [_read(url) for _ in range(calls)]
    return {"at": at, "first_ms": first, "next_ms": round(median(following))}


def _read(url: str) -> int:
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=35) as answer:
            answer.read()
    except (urllib.error.URLError, TimeoutError) as error:
        raise ProbeError(f"{url}: {error}") from error
    return round((time.perf_counter() - started) * 1000)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m perf.live_probe", description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--calls", type=int, default=3, choices=range(2, 6))
    parser.add_argument("--out", type=Path, required=True)
    arguments = parser.parse_args(argv)
    try:
        row = probe(arguments.url, arguments.calls)
    except ProbeError as error:
        print(f"not recorded: {error}", file=sys.stderr)
        return 1
    arguments.out.write_text(json.dumps(row) + "\n", encoding="utf-8")
    print(f"first call {row['first_ms']} ms, the next ones {row['next_ms']} ms")
    return 0


if __name__ == "__main__":
    sys.exit(main())

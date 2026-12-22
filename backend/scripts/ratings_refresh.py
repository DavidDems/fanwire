"""Refreshes the stored Fanwire Rating by hand (RATINGS-003).

    python scripts/ratings_refresh.py

The predictions batch's ratings step run once, under the same advisory lock
(`app.predictions.settlement.locked`) on the settings' DATABASE_URL: one replay
of every game from 1979-80, the three ratings tables rewritten where they
changed, committed. It prints the report, the elapsed time and the process's
peak memory. It refuses constants that are not the approved fit; `--unfitted`
runs the design's starting values instead, to measure the cost against a LOCAL
database before the fit exists (never against production). Exits 3 when the
batch holds the lock, 1 on any other failure, with its message redacted
(app.migrate.redact).
"""

from __future__ import annotations

import sys
from pathlib import Path

# scripts/ has no __init__.py: BACKEND_ROOT on sys.path makes `app` importable.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import argparse
import logging
import time

from app.dependencies import get_settings, open_session
from app.migrate import redact
from app.predictions import settlement
from app.ratings.params import STARTING_PARAMS
from app.ratings.service import RatingsNotFittedError, refresh_ratings


def peak_memory_mb() -> float | None:
    """The process's peak resident memory in MB, or None when unknown."""
    try:
        import resource  # POSIX

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return peak / (1024 * 1024 if sys.platform == "darwin" else 1024)
    except ImportError:
        pass
    try:  # Windows: PeakWorkingSetSize
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        kernel32 = ctypes.WinDLL("kernel32")  # type: ignore[attr-defined]
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        get_info = ctypes.WinDLL("psapi").GetProcessMemoryInfo  # type: ignore[attr-defined]
        get_info.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        get_info.restype = wintypes.BOOL
        ok = get_info(kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb)
        return counters.PeakWorkingSetSize / (1024 * 1024) if ok else None
    except (ImportError, AttributeError, OSError):
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Refresh the stored Fanwire Rating.")
    parser.add_argument(
        "--unfitted",
        action="store_true",
        help="use the design's starting values (measuring against a local database only)",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    started = time.perf_counter()
    try:
        session = open_session()
        try:
            with settlement.locked(session):
                report = refresh_ratings(session, params=STARTING_PARAMS if args.unfitted else None)
                session.commit()
        finally:
            session.close()
    except settlement.SettlementLocked as exc:
        print(f"not run: {exc}", file=sys.stderr)
        return 3
    except RatingsNotFittedError as exc:
        print(f"not run: {exc} (use --unfitted to measure locally)", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 -- reported redacted, exit 1
        try:
            url = get_settings().database_url
        except Exception:  # noqa: BLE001 -- settings may be the failure
            print(f"refresh failed: {type(exc).__name__}", file=sys.stderr)
        else:
            print(f"refresh failed: {redact(f'{type(exc).__name__}: {exc}', url)}", file=sys.stderr)
        return 1
    print(report.line())
    memory = peak_memory_mb()
    print(
        f"elapsed {time.perf_counter() - started:.1f} s, peak memory "
        + ("unknown" if memory is None else f"{memory:.0f} MB")
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

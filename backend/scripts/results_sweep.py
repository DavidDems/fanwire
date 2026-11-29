"""The results scraper's runner (EVENTS-020, ADR 0047), started by the PC's
Task Scheduler: `sweep` every 30 minutes around the clock (app.results.window
decides whether there is work) and `recheck` daily at 10:00 (the previous
ET day, or --date).

Usage, from `backend/`, with RESULTS_DATA_DIR, BALLDONTLIE_API_KEY and
SPORTS_DATA_BUCKET set, and AWS_PROFILE / AWS_DEFAULT_REGION for the default
credential chain:
    python scripts/results_sweep.py sweep [--invoke-load]
    python scripts/results_sweep.py recheck [--date YYYY-MM-DD] [--invoke-load]

One run at a time: `<data dir>/run.lock` held for less than 15 minutes means
another run is in progress, and this one exits 0 at once; an older lock was
left by a killed run and is replaced. The lock is removed when the run ends.

A sweep inside a window and every recheck use S3 (EVENTS-021): first the
season's schedule copy is refreshed from `nba-eoin/`
(app.results.upload.download_schedule; when that fails the existing copy is
used and one line says so), and after the run the season's built files are
uploaded to `nba-scraper/` (upload_season, recording `<data dir>/uploaded.json`).
A sweep outside every window makes no AWS call.

Shadow is the default: no Lambda client is made and nothing is invoked.
`--invoke-load` is the go-live switch (EVENTS-022): LOAD_FUNCTION_NAME is
then required, and after the uploads a run whose uploaded files have not
been loaded yet (it uploaded one, or an earlier invoke failed) invokes
SportsDataLoad asynchronously with {"seasons": [<season>], "source":
"scraper"}, once. The run's sweeps.jsonl line says whether it invoked.

Exit codes (Task Scheduler's "Last Run Result"): 0 done or nothing to do;
1 a game problem was reported (one line each on stderr); 2 configuration
(an unset variable or no schedule copy); 3 the source failed; 4 AWS sign-in
failed or was denied (run `aws sso login`; the files are kept and upload on
the next run), or the load could not be invoked (the next `--invoke-load`
run invokes again); 5 an upload was rejected by the guard. A configuration,
source, sign-in or rejection failure is one line on stderr, never a
traceback. The key is never printed.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import boto3  # type: ignore[import-untyped]  # no boto3 stubs/py.typed marker installed
from boto3.exceptions import S3UploadFailedError  # type: ignore[import-untyped]
from botocore.exceptions import (  # type: ignore[import-untyped]
    BotoCoreError,
    ClientError,
    NoCredentialsError,
    SSOTokenLoadError,
    TokenRetrievalError,
    UnauthorizedSSOTokenError,
)

from app.events.dataset import current_season
from app.events.upload_check import UploadRejected
from app.results.balldontlie import BalldontlieSource, SourceConfigError, SourceError
from app.results.csv_writer import schedule_copy_name
from app.results.source import ResultsSource
from app.results.sweep import (
    RunReport,
    ScheduleCopyMissing,
    recheck_day,
    run_recheck,
    run_sweep,
    schedule_dir,
    season_out_dir,
)
from app.results.upload import (
    SCHEDULE_PREFIX,
    download_schedule,
    invoke_load,
    invoke_outstanding,
    upload_season,
)
from app.results.window import window_day

DATA_DIR_VARIABLE = "RESULTS_DATA_DIR"
BUCKET_VARIABLE = "SPORTS_DATA_BUCKET"
LOAD_FUNCTION_VARIABLE = "LOAD_FUNCTION_NAME"
SSO_PROFILE = "fanwire-results-scraper"
LOCK_NAME = "run.lock"
UPLOADED_NAME = "uploaded.json"
LOCK_STALE_AFTER = timedelta(minutes=15)

EXIT_DONE = 0
EXIT_PROBLEM = 1
EXIT_CONFIG = 2
EXIT_SOURCE = 3
EXIT_SIGN_IN = 4
EXIT_REJECTED = 5

#: What botocore raises when the SSO sign-in is missing or expired. It raises
#: them at the first call, not when the client is built.
_SIGN_IN_ERRORS = (
    NoCredentialsError,
    SSOTokenLoadError,
    UnauthorizedSSOTokenError,
    TokenRetrievalError,
)


class _Locked(Exception):
    """Another run holds a lock younger than LOCK_STALE_AFTER."""


class _InvokeFailed(Exception):
    """SportsDataLoad could not be invoked; `cause` is what boto3 raised."""

    def __init__(self, cause: Exception) -> None:
        super().__init__(type(cause).__name__)
        self.cause = cause


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sweep balldontlie for final scores.")
    commands = parser.add_subparsers(dest="command", required=True)
    sweep = commands.add_parser(
        "sweep", help="one scheduled sweep (does nothing outside the window)"
    )
    recheck = commands.add_parser("recheck", help="recheck one day's unwritten games")
    recheck.add_argument("--date", type=date.fromisoformat, metavar="YYYY-MM-DD")
    for command in (sweep, recheck):
        command.add_argument(
            "--invoke-load",
            action="store_true",
            help=f"invoke SportsDataLoad after uploading (needs {LOAD_FUNCTION_VARIABLE})",
        )
    return parser.parse_args(argv)


@contextmanager
def _lock(data_dir: Path, now: datetime) -> Iterator[None]:
    lock = data_dir / LOCK_NAME
    if lock.exists():
        age = now.timestamp() - lock.stat().st_mtime
        if age < LOCK_STALE_AFTER.total_seconds():
            raise _Locked
        lock.unlink()
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise _Locked from None
    try:
        os.write(fd, f"{os.getpid()}\n".encode("ascii"))
        os.close(fd)
        yield
    finally:
        lock.unlink(missing_ok=True)


def _fail(message: str, code: int) -> int:
    print(f"results run failed: {message}", file=sys.stderr)
    return code


#: ClientError codes that mean the sign-in is refused or has run out: the
#: role's session credentials expire mid-run as ExpiredToken.
_REFUSED_CODES = frozenset({"AccessDenied", "ExpiredToken"})


def _is_sign_in_failure(exc: Exception) -> bool:
    # boto3's upload_file wraps a refused PutObject in S3UploadFailedError.
    if isinstance(exc, (*_SIGN_IN_ERRORS, S3UploadFailedError)):
        return True
    return (
        isinstance(exc, ClientError) and exc.response.get("Error", {}).get("Code") in _REFUSED_CODES
    )


def _invoke_failure(exc: Exception) -> str:
    """The one line for a failed invoke: the error's type and code only."""
    code = exc.response.get("Error", {}).get("Code") if isinstance(exc, ClientError) else None
    what = f"{type(exc).__name__} {code}" if code else type(exc).__name__
    hint = f"; run `aws sso login --profile {SSO_PROFILE}`" if _is_sign_in_failure(exc) else ""
    return (
        f"SportsDataLoad could not be invoked ({what}){hint}. The files are kept, "
        "and the next --invoke-load run invokes again"
    )


def _refresh_schedule(s3: Any, bucket: str, data_dir: Path, season: str) -> None:
    """Refresh the season's schedule copy from nba-eoin/. On failure the
    existing copy is used, and one line says so; with none, the run itself
    reports the missing copy."""
    try:
        download_schedule(s3, bucket, season, schedule_dir(data_dir))
    except (BotoCoreError, ClientError) as exc:
        copy = schedule_dir(data_dir) / schedule_copy_name(season)
        if copy.is_file():
            print(
                f"the schedule copy could not be refreshed from {SCHEDULE_PREFIX} "
                f"({type(exc).__name__}); using the existing {copy.name}"
            )


def _invoke(function_name: str, season: str, uploaded_path: Path) -> None:
    try:
        invoke_load(boto3.client("lambda"), function_name, season, uploaded_path)
    except (ClientError, *_SIGN_IN_ERRORS) as exc:
        raise _InvokeFailed(exc) from None


def _run(
    args: argparse.Namespace,
    when: datetime,
    source: ResultsSource,
    data_dir: Path,
    bucket: str,
    function_name: str | None,
) -> RunReport:
    """Refresh the schedule copy, run, then upload the season's files and,
    with `function_name` (the switch), invoke the load when the uploaded
    files are not loaded yet. A sweep outside every window does nothing at
    all, AWS included."""
    if args.command == "sweep":
        day = window_day(when)
        if day is None:
            return run_sweep(when, source=source, data_dir=data_dir)
    else:
        day = recheck_day(when, args.date)
    season = current_season(day)
    s3 = boto3.client("s3")
    _refresh_schedule(s3, bucket, data_dir, season)
    uploaded_path = data_dir / UPLOADED_NAME

    def publish() -> bool:
        out_dir = season_out_dir(data_dir, season)
        if not out_dir.is_dir():
            return False
        upload_season(s3, bucket, out_dir, season, uploaded_path)
        if function_name is None or not invoke_outstanding(uploaded_path):
            return False
        _invoke(function_name, season, uploaded_path)
        return True

    if args.command == "sweep":
        return run_sweep(when, source=source, data_dir=data_dir, publish=publish)
    return run_recheck(when, source=source, data_dir=data_dir, day=day, publish=publish)


def main(
    argv: list[str] | None = None,
    *,
    now: datetime | None = None,
    source: ResultsSource | None = None,
) -> int:
    args = _parse_args(argv)
    when = now if now is not None else datetime.now(UTC)

    data_dir_text = os.environ.get(DATA_DIR_VARIABLE, "").strip()
    if not data_dir_text:
        return _fail(f"{DATA_DIR_VARIABLE} is not set", EXIT_CONFIG)
    data_dir = Path(data_dir_text)
    if not data_dir.is_dir():
        return _fail(f"{DATA_DIR_VARIABLE} is not a directory: {data_dir}", EXIT_CONFIG)
    bucket = os.environ.get(BUCKET_VARIABLE, "").strip()
    if not bucket:
        return _fail(f"{BUCKET_VARIABLE} is not set", EXIT_CONFIG)
    function_name: str | None = None
    if args.invoke_load:
        function_name = os.environ.get(LOAD_FUNCTION_VARIABLE, "").strip()
        if not function_name:
            return _fail(f"{LOAD_FUNCTION_VARIABLE} is not set (--invoke-load)", EXIT_CONFIG)
    if source is None:
        try:
            source = BalldontlieSource.from_environment()
        except SourceConfigError as exc:
            return _fail(str(exc), EXIT_CONFIG)

    report: RunReport
    try:
        with _lock(data_dir, when):
            report = _run(args, when, source, data_dir, bucket, function_name)
    except _Locked:
        print("another results run is in progress")
        return EXIT_DONE
    except ScheduleCopyMissing as exc:
        return _fail(str(exc), EXIT_CONFIG)
    except SourceError as exc:
        return _fail(str(exc), EXIT_SOURCE)
    except UploadRejected as exc:
        return _fail(str(exc), EXIT_REJECTED)
    except _InvokeFailed as exc:
        return _fail(_invoke_failure(exc.cause), EXIT_SIGN_IN)
    except (*_SIGN_IN_ERRORS, S3UploadFailedError, ClientError) as exc:
        if not _is_sign_in_failure(exc):
            raise
        return _fail(
            f"AWS sign-in failed or was denied ({type(exc).__name__}); run "
            f"`aws sso login --profile {SSO_PROFILE}`. The files are kept and upload "
            "on the next run",
            EXIT_SIGN_IN,
        )

    for problem in report.problems:
        print(problem, file=sys.stderr)
    return EXIT_PROBLEM if report.problems else EXIT_DONE


if __name__ == "__main__":
    sys.exit(main())

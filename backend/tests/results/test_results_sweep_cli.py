"""backend/scripts/results_sweep.py: the sweep runner's CLI (EVENTS-020,
.ai/tasks/EVENTS-020/task.json).

`main(argv=None, *, now=None, source=None) -> int` with subcommands `sweep`
and `recheck [--date YYYY-MM-DD]`. It reads RESULTS_DATA_DIR and builds
`BalldontlieSource.from_environment()` (looked up on the class at call
time) unless a source is injected. Exit codes: 0 done, 1 a game problem,
2 configuration (one line on stderr naming what is missing), 3 the source
failed (one line, no traceback).

The lock is `<data_dir>/run.lock`; its age is `now` minus the file's
modification time, so the tests set that time with os.utime relative to
the injected `now`.
"""

from __future__ import annotations

import os
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import boto3
import pytest
from moto import mock_aws

from app.results.balldontlie import (
    KEY_VARIABLE,
    BalldontlieSource,
    RateLimiter,
    SourceRefused,
    SourceUnavailable,
)
from app.results.csv_writer import schedule_copy_name
from app.results.store import RawStore
from tests.results.support import (
    LAC,
    MIA,
    SECRET,
    FakeClock,
    FakeOpener,
    FakeResponse,
    FakeSource,
    http_error,
    page,
    raw_game,
    schedule_csv_row,
    write_schedule_csv,
)

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from scripts import results_sweep

SEASON = "2026-27"
SAT = date(2027, 1, 16)
A_ID = 22600010
A_BDL = 5010
A_WHEN = "2027-01-16T20:30:00.000Z"  # 15:30 EST; due 23:30Z
B_ID = 22600011
B_BDL = 5011
B_WHEN = "2027-01-17T00:00:00.000Z"  # 19:00 EST; due 03:00Z

IN_WINDOW = datetime(2027, 1, 17, 3, 0, tzinfo=UTC)  # Saturday 22:00 EST, both due
OUTSIDE = datetime(2027, 1, 16, 19, 30, tzinfo=UTC)  # Saturday 14:30 EST
RECHECK = datetime(2027, 1, 17, 15, 0, tzinfo=UTC)  # Sunday 10:00 EST


def _a(status_state: str = "final", **extra: Any) -> dict[str, Any]:
    return raw_game(game_id=A_BDL, when=A_WHEN, status_state=status_state, **extra)


def _b(status_state: str = "final", **extra: Any) -> dict[str, Any]:
    return raw_game(
        game_id=B_BDL, when=B_WHEN, home="LAC", visitor="MIA", status_state=status_state, **extra
    )


def _in_progress_b() -> dict[str, Any]:
    return _b("in_progress", home_score=50, visitor_score=48)


BUCKET = "sports-data-test"
REGION = "ca-central-1"


@pytest.fixture
def s3(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """A moto bucket (EVENTS-021: SPORTS_DATA_BUCKET is required and each run
    refreshes the schedule copy from nba-eoin/ and uploads to nba-scraper/),
    holding the same schedule copy as the data dir, so the refresh changes
    nothing these tests look at. Fake credentials, no profile."""
    monkeypatch.setenv("SPORTS_DATA_BUCKET", BUCKET)
    monkeypatch.setenv("AWS_DEFAULT_REGION", REGION)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    for name in ("AWS_PROFILE", "AWS_SESSION_TOKEN", "AWS_DEFAULT_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    with mock_aws():
        client = boto3.client("s3", region_name=REGION)
        client.create_bucket(
            Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": REGION}
        )
        yield client


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, s3: Any) -> Path:
    """RESULTS_DATA_DIR with Saturday's two games in the schedule copy (and
    the same copy under the bucket's nba-eoin/); the key variable is unset,
    so only an injected source can answer."""
    directory = tmp_path / "data"
    schedule = directory / "schedule" / schedule_copy_name(SEASON)
    write_schedule_csv(
        schedule,
        [
            schedule_csv_row(A_ID, "2027-01-16 15:30:00"),
            schedule_csv_row(B_ID, "2027-01-16 19:00:00", home=LAC, away=MIA),
        ],
    )
    s3.put_object(Bucket=BUCKET, Key=f"nba-eoin/{schedule.name}", Body=schedule.read_bytes())
    monkeypatch.setenv("RESULTS_DATA_DIR", str(directory))
    monkeypatch.delenv(KEY_VARIABLE, raising=False)
    return directory


def _files(directory: Path) -> set[Path]:
    return {path for path in directory.rglob("*") if path.is_file()}


def _stored(directory: Path) -> list[int]:
    return [record["nba_game_id"] for record in RawStore(directory).records(SEASON)]


def _assert_no_traceback(err: str) -> None:
    assert "Traceback" not in err


def _one_line(err: str) -> str:
    lines = [line for line in err.splitlines() if line.strip()]
    assert len(lines) == 1, f"expected one stderr line, got {lines!r}"
    return lines[0]


# ----------------------------------------------------------------- exit 0


def test_outside_the_window_exits_0_and_writes_nothing(
    data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    before = _files(data_dir)
    source = FakeSource([_a()])

    assert results_sweep.main(["sweep"], now=OUTSIDE, source=source) == 0

    assert source.calls == []
    assert _files(data_dir) == before
    _assert_no_traceback(capsys.readouterr().err)


def test_inside_the_window_with_nothing_due_exits_0(
    data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = FakeSource([_a()])
    now = datetime(2027, 1, 16, 20, 0, tzinfo=UTC)  # 15:00 EST, nothing due yet

    assert results_sweep.main(["sweep"], now=now, source=source) == 0

    assert source.calls == []
    assert (data_dir / "sweeps.jsonl").is_file()
    _assert_no_traceback(capsys.readouterr().err)


def test_a_sweep_that_writes_its_games_exits_0(
    data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = FakeSource([_a(), _b()])

    assert results_sweep.main(["sweep"], now=IN_WINDOW, source=source) == 0

    assert source.calls == [[SAT]]
    assert _stored(data_dir) == [A_ID, B_ID]
    assert (data_dir / "out" / SEASON / "Games.csv").is_file()
    _assert_no_traceback(capsys.readouterr().err)


def test_recheck_with_a_date_targets_that_day(
    data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = FakeSource([_a(), _b()])
    now = datetime(2027, 1, 25, 15, 0, tzinfo=UTC)

    assert results_sweep.main(["recheck", "--date", "2027-01-16"], now=now, source=source) == 0

    assert source.calls == [[SAT]]
    assert _stored(data_dir) == [A_ID, B_ID]
    _assert_no_traceback(capsys.readouterr().err)


def test_recheck_defaults_to_yesterday(data_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = FakeSource([_a(), _b()])

    assert results_sweep.main(["recheck"], now=RECHECK, source=source) == 0

    assert source.calls == [[SAT]]
    _assert_no_traceback(capsys.readouterr().err)


# ----------------------------------------------------------------- exit 1


def test_an_unmatched_game_exits_1(data_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    stranger = raw_game(game_id=9001, when=A_WHEN, home="LAL", visitor="MIA")
    source = FakeSource([_a(), stranger])

    assert results_sweep.main(["sweep"], now=IN_WINDOW, source=source) == 1

    assert _stored(data_dir) == [A_ID]
    _assert_no_traceback(capsys.readouterr().err)


def test_a_game_still_not_final_a_day_later_exits_1(
    data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = FakeSource([_a(), _in_progress_b()])

    assert results_sweep.main(["recheck"], now=RECHECK, source=source) == 1

    assert source.calls == [[SAT]]
    out, err = capsys.readouterr()
    assert "still not Final a day later" in out + err
    _assert_no_traceback(err)


# ----------------------------------------------------------------- exit 2


@pytest.mark.parametrize("argv", [["sweep"], ["recheck"]])
def test_an_unset_data_dir_exits_2_naming_it(
    data_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
) -> None:
    monkeypatch.delenv("RESULTS_DATA_DIR")
    source = FakeSource([_a()])

    assert results_sweep.main(argv, now=IN_WINDOW, source=source) == 2

    assert source.calls == []
    err = capsys.readouterr().err
    _assert_no_traceback(err)
    assert "RESULTS_DATA_DIR" in _one_line(err)


@pytest.mark.parametrize(("argv", "now"), [(["sweep"], IN_WINDOW), (["recheck"], RECHECK)])
def test_no_schedule_copy_exits_2_naming_it(
    data_dir: Path,
    s3: Any,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
    now: datetime,
) -> None:
    # No local copy and none in the bucket to refresh it from (EVENTS-021):
    # still one line, naming the file.
    (data_dir / "schedule" / schedule_copy_name(SEASON)).unlink()
    s3.delete_object(Bucket=BUCKET, Key=f"nba-eoin/{schedule_copy_name(SEASON)}")
    source = FakeSource([_a()])

    assert results_sweep.main(argv, now=now, source=source) == 2

    assert source.calls == []
    err = capsys.readouterr().err
    _assert_no_traceback(err)
    assert schedule_copy_name(SEASON) in _one_line(err)


def test_an_unset_key_exits_2_naming_it(data_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert results_sweep.main(["sweep"], now=IN_WINDOW) == 2

    err = capsys.readouterr().err
    _assert_no_traceback(err)
    assert KEY_VARIABLE in _one_line(err)
    assert not (data_dir / "raw").exists()


# ----------------------------------------------------------------- exit 3


@pytest.mark.parametrize(
    "failure",
    [
        SourceUnavailable("GET /nba/v1/games answered 503", 503),
        SourceRefused("GET /nba/v1/games answered 401: the key was refused", 401),
    ],
    ids=["unavailable", "refused"],
)
@pytest.mark.parametrize(("argv", "now"), [(["sweep"], IN_WINDOW), (["recheck"], RECHECK)])
def test_a_source_failure_exits_3_in_one_line_without_a_traceback(
    data_dir: Path,
    capsys: pytest.CaptureFixture[str],
    failure: Exception,
    argv: list[str],
    now: datetime,
) -> None:
    source = FakeSource(failure)

    assert results_sweep.main(argv, now=now, source=source) == 3

    assert source.calls == [[SAT]]
    err = capsys.readouterr().err
    _assert_no_traceback(err)
    _one_line(err)
    assert _stored(data_dir) == []


# --------------------------------------------------------------------- lock


def _lock(directory: Path, age: timedelta, now: datetime) -> Path:
    lock = directory / "run.lock"
    lock.write_text("held\n", encoding="utf-8")
    stamp = (now - age).timestamp()
    os.utime(lock, (stamp, stamp))
    return lock


def test_a_fresh_lock_means_another_run_exits_0_writing_nothing(
    data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lock = _lock(data_dir, timedelta(minutes=14), IN_WINDOW)
    before = {path: path.read_bytes() for path in _files(data_dir)}
    source = FakeSource([_a(), _b()])

    assert results_sweep.main(["sweep"], now=IN_WINDOW, source=source) == 0

    out, err = capsys.readouterr()
    assert "another results run is in progress" in out + err
    _assert_no_traceback(err)
    assert source.calls == []
    assert lock.exists(), "the other run's lock was removed"
    assert {path: path.read_bytes() for path in _files(data_dir)} == before


def test_a_stale_lock_is_replaced_and_removed_when_the_run_ends(data_dir: Path) -> None:
    lock = _lock(data_dir, timedelta(minutes=16), IN_WINDOW)
    held: list[bool] = []

    def answer(dates: list[date]) -> list[dict[str, Any]]:
        held.append(lock.exists())
        return [_a(), _b()]

    source = FakeSource(answer)

    assert results_sweep.main(["sweep"], now=IN_WINDOW, source=source) == 0

    assert source.calls == [[SAT]]
    assert held == [True], "the run did not hold the lock while it asked the source"
    assert not lock.exists()
    assert _stored(data_dir) == [A_ID, B_ID]


@pytest.mark.parametrize(("argv", "now"), [(["sweep"], IN_WINDOW), (["recheck"], RECHECK)])
def test_the_lock_is_removed_when_the_run_ends(
    data_dir: Path, argv: list[str], now: datetime
) -> None:
    assert results_sweep.main(argv, now=now, source=FakeSource([_a(), _b()])) == 0
    assert not (data_dir / "run.lock").exists()


def test_the_lock_is_removed_after_a_source_failure(data_dir: Path) -> None:
    source = FakeSource(SourceUnavailable("GET /nba/v1/games answered 503", 503))

    assert results_sweep.main(["sweep"], now=IN_WINDOW, source=source) == 3

    assert not (data_dir / "run.lock").exists()


def test_the_lock_is_removed_after_an_unexpected_error(data_dir: Path) -> None:
    source = FakeSource(RuntimeError("boom"))

    try:
        results_sweep.main(["sweep"], now=IN_WINDOW, source=source)
    except RuntimeError:
        pass  # whether main re-raises an unexpected error is not pinned here

    assert source.calls == [[SAT]]

    assert not (data_dir / "run.lock").exists()


# --------------------------------------------------------- the key is never shown


def test_the_key_never_appears_in_output_or_files(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The real adapter, built by from_environment() from the variable,
    over a fake opener: a sweep that writes A, a recheck that finds B still
    in progress, and a recheck the API refuses."""
    monkeypatch.setenv(KEY_VARIABLE, SECRET)
    clock = FakeClock()
    opener = FakeOpener(
        [
            FakeResponse(page([_a(), _in_progress_b()])),
            FakeResponse(page([_a(), _in_progress_b()])),
            http_error("https://api.balldontlie.io/nba/v1/games", 401),
        ],
        clock,
    )

    def from_environment(cls: type[BalldontlieSource]) -> BalldontlieSource:
        return cls(
            os.environ[KEY_VARIABLE],
            opener=opener,
            limiter=RateLimiter(clock=clock, sleep=clock.sleep),
        )

    monkeypatch.setattr(BalldontlieSource, "from_environment", classmethod(from_environment))

    codes = [
        results_sweep.main(["sweep"], now=IN_WINDOW),
        results_sweep.main(["recheck"], now=RECHECK),
        results_sweep.main(["recheck", "--date", "2027-01-16"], now=RECHECK),
    ]

    assert codes == [0, 1, 3]
    assert len(opener.requests) == 3
    out, err = capsys.readouterr()
    assert SECRET not in out
    assert SECRET not in err
    _assert_no_traceback(err)
    for path in _files(data_dir):
        assert SECRET.encode() not in path.read_bytes(), f"the key is in {path}"

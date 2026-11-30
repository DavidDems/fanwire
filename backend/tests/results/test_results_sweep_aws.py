"""backend/scripts/results_sweep.py and AWS (EVENTS-021,
.ai/tasks/EVENTS-021/task.json).

The sweep and the recheck build an S3 client from the default credential
chain and read SPORTS_DATA_BUCKET (required: exit 2 when unset). A run that
would request the source first refreshes the schedule copy from
`nba-eoin/` (app.results.upload.download_schedule); when that fails it uses
the existing copy and says so in one line. After writing it uploads the
season to `nba-scraper/` (upload_season, recording `<data dir>/uploaded.json`).
It never creates a Lambda client.

A sign-in failure (NoCredentialsError, SSOTokenLoadError,
UnauthorizedSSOTokenError, TokenRetrievalError) or an AccessDenied
ClientError ends the run with exit 4 and one line naming
`aws sso login --profile fanwire-results-scraper` and that the files are
kept; UploadRejected exits 5 with its message. Neither touches the built
files or the raw store, and the next run uploads.

The seam: every boto3 client is made through `boto3.session.Session.client`
(boto3.client included), which these tests replace. An "s3" client is the
moto client behind a recording wrapper that can be told to fail; any other
service fails the test. No real AWS: fake credentials, no profile.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import boto3
import boto3.session
import pytest
from botocore.exceptions import (
    ClientError,
    NoCredentialsError,
    SSOTokenLoadError,
    TokenRetrievalError,
    UnauthorizedSSOTokenError,
)
from moto import mock_aws

from app.results.balldontlie import KEY_VARIABLE
from app.results.csv_writer import GAMES_HEADER, schedule_copy_name
from app.results.store import RawStore
from app.results.upload import SCRAPER_PREFIX
from tests.results.support import (
    LAC,
    MIA,
    FakeSource,
    raw_game,
    schedule_csv_row,
    write_schedule_csv,
)

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from scripts import results_sweep

BUCKET = "fanwire-sports-data-test"
REGION = "ca-central-1"
SEASON = "2026-27"
SCHEDULE = schedule_copy_name(SEASON)
EOIN_SCHEDULE = f"nba-eoin/{SCHEDULE}"
FIVE = ("Games.csv", "PlayerStatistics.csv", "TeamStatistics.csv", "Players.csv", SCHEDULE)
SSO_LOGIN = "aws sso login --profile fanwire-results-scraper"

SAT = date(2027, 1, 16)
A_ID = 22600010
A_BDL = 5010
A_WHEN = "2027-01-16T20:30:00.000Z"
B_ID = 22600011
B_BDL = 5011
B_WHEN = "2027-01-17T00:00:00.000Z"
LATER_ID = 22600050

IN_WINDOW = datetime(2027, 1, 17, 3, 0, tzinfo=UTC)  # Saturday 22:00 EST, both due
RECHECK = datetime(2027, 1, 17, 15, 0, tzinfo=UTC)  # Sunday 10:00 EST


def _a(status_state: str = "final") -> dict[str, Any]:
    return raw_game(game_id=A_BDL, when=A_WHEN, status_state=status_state)


def _b(status_state: str = "final") -> dict[str, Any]:
    extra: dict[str, Any] = {}
    if status_state != "final":
        extra = {"home_score": 50, "visitor_score": 48}
    return raw_game(
        game_id=B_BDL,
        when=B_WHEN,
        home="LAC",
        visitor="MIA",
        status_state=status_state,
        **extra,
    )


def _schedule_rows(with_later_game: bool) -> list[dict[str, str]]:
    rows = [
        schedule_csv_row(A_ID, "2027-01-16 15:30:00"),
        schedule_csv_row(B_ID, "2027-01-16 19:00:00", home=LAC, away=MIA),
    ]
    if with_later_game:
        rows.append(schedule_csv_row(LATER_ID, "2027-01-20 19:30:00"))
    return rows


# --------------------------------------------------------------------- the S3 fake


class S3Recorder:
    """The moto client behind a wrapper. Every call is appended to `events`
    as ("s3", method, text of its arguments); `fail(method, args)` may
    return an exception for the call to raise instead."""

    def __init__(self, client: Any, events: list[tuple[str, ...]]) -> None:
        self._client = client
        self.events = events
        self.fail: Callable[[str, str], BaseException | None] = lambda method, args: None

    def __getattr__(self, name: str) -> Any:
        method = getattr(self._client, name)
        if not callable(method):
            return method

        def call(*args: Any, **kwargs: Any) -> Any:
            text = " ".join([*map(str, args), *map(str, kwargs.values())])
            self.events.append(("s3", name, text))
            error = self.fail(name, text)
            if error is not None:
                raise error
            return method(*args, **kwargs)

        return call

    def uploads(self) -> list[str]:
        return [e[2] for e in self.events if e[0] == "s3" and e[1] == "upload_file"]


class World:
    def __init__(self, client: Any, data_dir: Path) -> None:
        self.events: list[tuple[str, ...]] = []
        self.s3 = S3Recorder(client, self.events)
        self.client = client
        self.data_dir = data_dir
        self.services: list[str] = []

    def keys(self, prefix: str = "") -> set[str]:
        listed = self.client.list_objects_v2(Bucket=BUCKET, Prefix=prefix)
        return {o["Key"] for o in listed.get("Contents", [])}

    def body(self, key: str) -> bytes:
        return self.client.get_object(Bucket=BUCKET, Key=key)["Body"].read()

    def source(self, answer: Any) -> FakeSource:
        """A FakeSource whose every call is logged in `events` first."""

        def logged(dates: list[date]) -> list[dict[str, Any]]:
            self.events.append(("source",))
            if isinstance(answer, BaseException):
                raise answer
            return list(answer(dates) if callable(answer) else answer)

        return FakeSource(logged)

    def out(self, name: str) -> Path:
        return self.data_dir / "out" / SEASON / name


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """RESULTS_DATA_DIR with Saturday's two games in the local schedule copy;
    the bucket's nba-eoin/ copy has one more (later) game, so a refresh is
    visible. SPORTS_DATA_BUCKET set; fake credentials; no profile; no key."""
    directory = tmp_path / "data"
    write_schedule_csv(directory / "schedule" / SCHEDULE, _schedule_rows(False))
    monkeypatch.setenv("RESULTS_DATA_DIR", str(directory))
    monkeypatch.delenv(KEY_VARIABLE, raising=False)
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
        fresh = tmp_path / "fresh" / SCHEDULE
        write_schedule_csv(fresh, _schedule_rows(True))
        client.put_object(Bucket=BUCKET, Key=EOIN_SCHEDULE, Body=fresh.read_bytes())
        state = World(client, directory)

        def session_client(self: Any, service_name: str, *args: Any, **kwargs: Any) -> Any:
            state.services.append(service_name)
            if service_name != "s3":
                raise AssertionError(f"the results run created a {service_name} client")
            return state.s3

        monkeypatch.setattr(boto3.session.Session, "client", session_client)
        yield state

    assert "lambda" not in state.services


def _assert_no_traceback(err: str) -> None:
    assert "Traceback" not in err


def _lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.strip()]


def _one_line(err: str) -> str:
    lines = _lines(err)
    assert len(lines) == 1, f"expected one stderr line, got {lines!r}"
    return lines[0]


def _stored(world: World) -> list[int]:
    return sorted(r["nba_game_id"] for r in RawStore(world.data_dir).records(SEASON))


def _files(directory: Path) -> dict[Path, bytes]:
    return {p: p.read_bytes() for p in directory.rglob("*") if p.is_file()}


def _scraper_failure(error: BaseException) -> Callable[[str, str], BaseException | None]:
    """Fail every call that touches nba-scraper/ (the check and the upload);
    the nba-eoin/ schedule refresh still works."""

    def fail(method: str, text: str) -> BaseException | None:
        if method == "upload_file" or SCRAPER_PREFIX in text:
            return error
        return None

    return fail


# ---------------------------------------------------------------- configuration


@pytest.mark.parametrize(("argv", "now"), [(["sweep"], IN_WINDOW), (["recheck"], RECHECK)])
def test_an_unset_bucket_exits_2_naming_it(
    world: World,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
    now: datetime,
) -> None:
    monkeypatch.delenv("SPORTS_DATA_BUCKET")
    source = world.source([_a(), _b()])

    assert results_sweep.main(argv, now=now, source=source) == 2

    assert source.calls == []
    err = capsys.readouterr().err
    _assert_no_traceback(err)
    assert "SPORTS_DATA_BUCKET" in _one_line(err)
    assert not any(event[0] == "s3" for event in world.events)
    assert not (world.data_dir / "raw").exists()


# ---------------------------------------------------------------- the happy path


@pytest.mark.parametrize(("argv", "now"), [(["sweep"], IN_WINDOW), (["recheck"], RECHECK)])
def test_the_schedule_is_refreshed_before_the_source_is_asked_and_uploads_follow(
    world: World, capsys: pytest.CaptureFixture[str], argv: list[str], now: datetime
) -> None:
    source = world.source([_a(), _b()])

    assert results_sweep.main(argv, now=now, source=source) == 0

    assert source.calls == [[SAT]]
    asked = world.events.index(("source",))
    refreshed = [i for i, e in enumerate(world.events) if e[0] == "s3" and EOIN_SCHEDULE in e[2]]
    assert refreshed and refreshed[0] < asked, world.events
    uploads = [i for i, e in enumerate(world.events) if e[0] == "s3" and e[1] == "upload_file"]
    assert uploads and min(uploads) > asked
    fresh = world.body(EOIN_SCHEDULE)
    assert (world.data_dir / "schedule" / SCHEDULE).read_bytes() == fresh
    assert world.keys(SCRAPER_PREFIX) == {f"{SCRAPER_PREFIX}{name}" for name in FIVE}
    for name in FIVE:
        assert world.body(f"{SCRAPER_PREFIX}{name}") == world.out(name).read_bytes()
    assert world.body(f"{SCRAPER_PREFIX}{SCHEDULE}") == fresh
    assert world.body(EOIN_SCHEDULE) == fresh, "nba-eoin/ is only read"
    _assert_no_traceback(capsys.readouterr().err)


def test_no_key_outside_nba_scraper_is_written(world: World) -> None:
    before = world.keys()

    assert results_sweep.main(["sweep"], now=IN_WINDOW, source=world.source([_a(), _b()])) == 0

    assert world.keys() - before == {f"{SCRAPER_PREFIX}{name}" for name in FIVE}
    assert all(SCRAPER_PREFIX in text for text in world.s3.uploads())


def test_a_lambda_client_is_never_created(world: World) -> None:
    results_sweep.main(["sweep"], now=IN_WINDOW, source=world.source([_a(), _b()]))
    results_sweep.main(["recheck"], now=RECHECK, source=world.source([_a(), _b()]))

    assert "lambda" not in world.services
    assert set(world.services) <= {"s3"}


@pytest.mark.parametrize(("argv", "now"), [(["sweep"], IN_WINDOW), (["recheck"], RECHECK)])
def test_a_failed_refresh_uses_the_existing_copy_and_says_so_in_one_line(
    world: World, capsys: pytest.CaptureFixture[str], argv: list[str], now: datetime
) -> None:
    world.client.delete_object(Bucket=BUCKET, Key=EOIN_SCHEDULE)
    local = (world.data_dir / "schedule" / SCHEDULE).read_bytes()
    source = world.source([_a(), _b()])

    assert results_sweep.main(argv, now=now, source=source) == 0

    assert source.calls == [[SAT]]
    assert _stored(world) == [A_ID, B_ID]
    assert (world.data_dir / "schedule" / SCHEDULE).read_bytes() == local
    out, err = capsys.readouterr()
    _assert_no_traceback(err)
    said = [line for line in _lines(out + err) if "schedule" in line.lower()]
    assert len(said) == 1, f"expected one line about the schedule copy, got {said!r}"
    assert world.body(f"{SCRAPER_PREFIX}{SCHEDULE}") == local


# ---------------------------------------------------------------- exit 4: sign-in


SIGN_IN_ERRORS = [
    NoCredentialsError(),
    SSOTokenLoadError(error_msg="the SSO token has expired"),
    UnauthorizedSSOTokenError(),
    TokenRetrievalError(provider="sso", error_msg="the SSO token has expired"),
    ClientError({"Error": {"Code": "AccessDenied", "Message": "Access Denied"}}, "PutObject"),
]
SIGN_IN_IDS = ["no-credentials", "sso-load", "sso-unauthorized", "token-retrieval", "denied"]


@pytest.mark.parametrize("error", SIGN_IN_ERRORS, ids=SIGN_IN_IDS)
@pytest.mark.parametrize(("argv", "now"), [(["sweep"], IN_WINDOW), (["recheck"], RECHECK)])
def test_a_sign_in_failure_exits_4_in_one_line_and_keeps_the_files(
    world: World,
    capsys: pytest.CaptureFixture[str],
    error: BaseException,
    argv: list[str],
    now: datetime,
) -> None:
    world.s3.fail = _scraper_failure(error)

    assert results_sweep.main(argv, now=now, source=world.source([_a(), _b()])) == 4

    err = capsys.readouterr().err
    _assert_no_traceback(err)
    line = _one_line(err)
    assert SSO_LOGIN in line
    assert "kept" in line.lower()
    assert _stored(world) == [A_ID, B_ID]
    for name in FIVE:
        assert world.out(name).is_file(), f"{name} was not kept"
    assert str(A_ID) in world.out("Games.csv").read_text(encoding="utf-8")
    assert world.keys(SCRAPER_PREFIX) == set()
    assert not (world.data_dir / "run.lock").exists()


def test_a_sign_in_failure_leaves_the_raw_store_and_built_files_as_written(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    """What the failed run wrote stays as written: the failure deletes
    nothing, and a later run with nothing new leaves it byte for byte."""
    world.s3.fail = _scraper_failure(UnauthorizedSSOTokenError())
    assert results_sweep.main(["sweep"], now=IN_WINDOW, source=world.source([_a(), _b()])) == 4
    raw = _files(world.data_dir / "raw")
    built = _files(world.data_dir / "out")
    assert raw and built

    world.s3.fail = lambda method, text: None
    later = IN_WINDOW + timedelta(minutes=30)
    assert results_sweep.main(["sweep"], now=later, source=world.source([_a(), _b()])) == 0

    assert _files(world.data_dir / "raw") == raw
    assert _files(world.data_dir / "out") == built


def test_the_next_run_uploads_after_a_failed_one(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    world.s3.fail = _scraper_failure(UnauthorizedSSOTokenError())
    first = world.source([_a(), _b("in_progress")])
    assert results_sweep.main(["sweep"], now=IN_WINDOW, source=first) == 4
    assert _stored(world) == [A_ID]
    assert world.keys(SCRAPER_PREFIX) == set()

    world.s3.fail = lambda method, text: None
    later = IN_WINDOW + timedelta(minutes=30)
    assert results_sweep.main(["sweep"], now=later, source=world.source([_a(), _b()])) == 0

    assert _stored(world) == [A_ID, B_ID]
    assert world.keys(SCRAPER_PREFIX) == {f"{SCRAPER_PREFIX}{name}" for name in FIVE}
    for name in FIVE:
        assert world.body(f"{SCRAPER_PREFIX}{name}") == world.out(name).read_bytes()
    games = world.body(f"{SCRAPER_PREFIX}Games.csv").decode("utf-8")
    assert str(A_ID) in games
    assert str(B_ID) in games


# ---------------------------------------------------------------- exit 5: rejected


@pytest.mark.parametrize(("argv", "now"), [(["sweep"], IN_WINDOW), (["recheck"], RECHECK)])
def test_a_rejected_upload_exits_5_with_its_message(
    world: World, capsys: pytest.CaptureFixture[str], argv: list[str], now: datetime
) -> None:
    row = b"22600001" + b"," * (len(GAMES_HEADER) - 1) + b"\n"
    bigger = (",".join(GAMES_HEADER) + "\n").encode("utf-8") + row * 40
    world.client.put_object(Bucket=BUCKET, Key=f"{SCRAPER_PREFIX}Games.csv", Body=bigger)

    assert results_sweep.main(argv, now=now, source=world.source([_a(), _b()])) == 5

    err = capsys.readouterr().err
    _assert_no_traceback(err)
    line = _one_line(err)
    assert "Games.csv rejected, it is smaller than the bucket copy" in line
    assert world.body(f"{SCRAPER_PREFIX}Games.csv") == bigger
    assert world.keys(SCRAPER_PREFIX) == {f"{SCRAPER_PREFIX}Games.csv"}
    assert _stored(world) == [A_ID, B_ID]
    for name in FIVE:
        assert world.out(name).is_file(), f"{name} was not kept"
    assert not (world.data_dir / "run.lock").exists()

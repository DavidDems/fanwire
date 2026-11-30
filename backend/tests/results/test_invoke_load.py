"""results_sweep.py --invoke-load: the go-live switch (EVENTS-022,
.ai/tasks/EVENTS-022/task.json).

Shadow is the default: without `--invoke-load` no Lambda client is made and
every sweeps.jsonl line has `"invoked": false`. With it, LOAD_FUNCTION_NAME
is required (exit 2, one line naming it), and a run that uploaded a file,
or that finds an earlier invoke outstanding, calls

    invoke(FunctionName=<LOAD_FUNCTION_NAME>, InvocationType="Event",
           Payload=json.dumps({"seasons": [season], "source": "scraper"}).encode())

once, after the uploads. A run with nothing uploaded and nothing
outstanding invokes nothing. A failed invoke (any ClientError, or
EVENTS-021's sign-in errors) exits 4 with one line, keeps every file, and
the next `--invoke-load` run invokes again.

The seam, as in test_results_sweep_aws.py: `boto3.session.Session.client`
(boto3.client included) is replaced. "s3" is the moto client behind a
recorder, "lambda" a support.FakeLambda (no moto Lambda), any other
service fails the test. No real AWS: fake credentials, no profile.
"""

from __future__ import annotations

import json
import os
import sys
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

from app.results.balldontlie import KEY_VARIABLE, BalldontlieSource, RateLimiter
from app.results.csv_writer import schedule_copy_name
from app.results.store import RawStore
from app.results.upload import SCRAPER_PREFIX
from tests.results.support import (
    LAC,
    MIA,
    SECRET,
    FakeClock,
    FakeLambda,
    FakeOpener,
    FakeResponse,
    FakeSource,
    page,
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
FIVE = ("Games.csv", "PlayerStatistics.csv", "TeamStatistics.csv", "Players.csv", SCHEDULE)
FUNCTION = "arn:aws:lambda:ca-central-1:123456789012:function:SportsDataLoad-test"
PAYLOAD = json.dumps({"seasons": [SEASON], "source": "scraper"}).encode()
EXPECTED_INVOKE = {"FunctionName": FUNCTION, "InvocationType": "Event", "Payload": PAYLOAD}
AWS_SECRET = "fake-aws-secret-not-real-022"

SAT = date(2027, 1, 16)
A_ID = 22600010
A_BDL = 5010
A_WHEN = "2027-01-16T20:30:00.000Z"  # 15:30 EST
B_ID = 22600011
B_BDL = 5011
B_WHEN = "2027-01-17T00:00:00.000Z"  # 19:00 EST, LAC v MIA

IN_WINDOW = datetime(2027, 1, 17, 3, 0, tzinfo=UTC)  # Saturday 22:00 EST, both due
LATER = IN_WINDOW + timedelta(minutes=30)
LATEST = IN_WINDOW + timedelta(minutes=60)
EARLY = datetime(2027, 1, 16, 20, 0, tzinfo=UTC)  # Saturday 15:00 EST, nothing due
OUTSIDE = datetime(2027, 1, 16, 19, 30, tzinfo=UTC)  # Saturday 14:30 EST
RECHECK = datetime(2027, 1, 17, 15, 0, tzinfo=UTC)  # Sunday 10:00 EST

MODES = [(["sweep"], IN_WINDOW), (["recheck"], RECHECK)]
MODE_IDS = ["sweep", "recheck"]


def _a(status_state: str = "final") -> dict[str, Any]:
    return raw_game(game_id=A_BDL, when=A_WHEN, status_state=status_state)


def _b(status_state: str = "final") -> dict[str, Any]:
    extra: dict[str, Any] = {}
    if status_state != "final":
        extra = {"home_score": 50, "visitor_score": 48}
    return raw_game(
        game_id=B_BDL, when=B_WHEN, home="LAC", visitor="MIA", status_state=status_state, **extra
    )


class S3Recorder:
    """The moto client behind a wrapper: every call is appended to `events`
    as ("s3", method, text of its arguments); `fail(method, text)` may
    return an exception for the call to raise instead."""

    def __init__(self, client: Any, events: list[tuple[str, ...]]) -> None:
        self._client = client
        self.events = events
        self.fail: Any = lambda method, text: None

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


class World:
    def __init__(self, client: Any, data_dir: Path) -> None:
        self.events: list[tuple[str, ...]] = []
        self.client = client
        self.s3 = S3Recorder(client, self.events)
        self.lam = FakeLambda(self.events)
        self.data_dir = data_dir
        self.services: list[str] = []

    def keys(self, prefix: str = "") -> set[str]:
        listed = self.client.list_objects_v2(Bucket=BUCKET, Prefix=prefix)
        return {o["Key"] for o in listed.get("Contents", [])}

    def log(self) -> list[dict[str, Any]]:
        path = self.data_dir / "sweeps.jsonl"
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line]

    def stored(self) -> list[int]:
        return sorted(r["nba_game_id"] for r in RawStore(self.data_dir).records(SEASON))

    def out(self, name: str) -> Path:
        return self.data_dir / "out" / SEASON / name


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """RESULTS_DATA_DIR with Saturday's two games in the schedule copy, the
    same copy under the bucket's nba-eoin/; SPORTS_DATA_BUCKET and
    LOAD_FUNCTION_NAME set; fake credentials; no profile; no key."""
    directory = tmp_path / "data"
    rows = [
        schedule_csv_row(A_ID, "2027-01-16 15:30:00"),
        schedule_csv_row(B_ID, "2027-01-16 19:00:00", home=LAC, away=MIA),
    ]
    schedule = write_schedule_csv(directory / "schedule" / SCHEDULE, rows)
    monkeypatch.setenv("RESULTS_DATA_DIR", str(directory))
    monkeypatch.delenv(KEY_VARIABLE, raising=False)
    monkeypatch.setenv("SPORTS_DATA_BUCKET", BUCKET)
    monkeypatch.setenv("LOAD_FUNCTION_NAME", FUNCTION)
    monkeypatch.setenv("AWS_DEFAULT_REGION", REGION)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", AWS_SECRET)
    for name in ("AWS_PROFILE", "AWS_SESSION_TOKEN", "AWS_DEFAULT_PROFILE"):
        monkeypatch.delenv(name, raising=False)

    with mock_aws():
        client = boto3.client("s3", region_name=REGION)
        client.create_bucket(
            Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": REGION}
        )
        client.put_object(Bucket=BUCKET, Key=f"nba-eoin/{SCHEDULE}", Body=schedule.read_bytes())
        state = World(client, directory)

        def session_client(self: Any, service_name: str, *args: Any, **kwargs: Any) -> Any:
            state.services.append(service_name)
            if service_name == "s3":
                return state.s3
            if service_name == "lambda":
                return state.lam
            raise AssertionError(f"the results run created a {service_name} client")

        monkeypatch.setattr(boto3.session.Session, "client", session_client)
        yield state


def _one_line(err: str) -> str:
    lines = [line for line in err.splitlines() if line.strip()]
    assert len(lines) == 1, f"expected one stderr line, got {lines!r}"
    return lines[0]


def _after_uploads(world: World) -> None:
    """Every invoke comes after the run's last upload."""
    uploads = [i for i, e in enumerate(world.events) if e[:2] == ("s3", "upload_file")]
    invokes = [i for i, e in enumerate(world.events) if e[0] == "lambda"]
    assert uploads and invokes
    assert min(invokes) > max(uploads), world.events


# ------------------------------------------------------------------ shadow


@pytest.mark.parametrize(("argv", "now"), MODES, ids=MODE_IDS)
def test_without_the_switch_no_lambda_client_and_invoked_false(
    world: World, capsys: pytest.CaptureFixture[str], argv: list[str], now: datetime
) -> None:
    assert results_sweep.main(argv, now=now, source=FakeSource([_a(), _b()])) == 0

    assert world.stored() == [A_ID, B_ID]
    assert world.keys(SCRAPER_PREFIX) == {f"{SCRAPER_PREFIX}{n}" for n in FIVE}
    assert "lambda" not in world.services
    assert world.lam.calls == []
    (line,) = world.log()
    assert line["invoked"] is False
    assert "Traceback" not in capsys.readouterr().err


def test_without_the_switch_load_function_name_is_not_needed(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("LOAD_FUNCTION_NAME")

    assert results_sweep.main(["sweep"], now=IN_WINDOW, source=FakeSource([_a(), _b()])) == 0

    assert "lambda" not in world.services


def test_an_in_window_line_with_nothing_due_says_invoked_false(world: World) -> None:
    assert results_sweep.main(["sweep"], now=EARLY, source=FakeSource([_a()])) == 0

    (line,) = world.log()
    assert line["requested"] is False
    assert line["invoked"] is False


# ------------------------------------------------------------------ exit 2


@pytest.mark.parametrize(("argv", "now"), MODES, ids=MODE_IDS)
def test_the_switch_without_load_function_name_exits_2_naming_it(
    world: World,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
    now: datetime,
) -> None:
    monkeypatch.delenv("LOAD_FUNCTION_NAME")
    source = FakeSource([_a(), _b()])

    assert results_sweep.main([*argv, "--invoke-load"], now=now, source=source) == 2

    err = capsys.readouterr().err
    assert "Traceback" not in err
    assert "LOAD_FUNCTION_NAME" in _one_line(err)
    assert source.calls == []
    assert world.lam.calls == []
    assert world.stored() == []


def test_a_blank_load_function_name_exits_2(
    world: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("LOAD_FUNCTION_NAME", "  ")

    code = results_sweep.main(["sweep", "--invoke-load"], now=IN_WINDOW, source=FakeSource([]))

    assert code == 2
    assert "LOAD_FUNCTION_NAME" in _one_line(capsys.readouterr().err)


# ------------------------------------------------------------------ the invoke


@pytest.mark.parametrize(("argv", "now"), MODES, ids=MODE_IDS)
def test_a_run_that_uploaded_invokes_once_with_the_exact_payload(
    world: World, capsys: pytest.CaptureFixture[str], argv: list[str], now: datetime
) -> None:
    code = results_sweep.main([*argv, "--invoke-load"], now=now, source=FakeSource([_a(), _b()]))

    assert code == 0
    assert world.lam.calls == [EXPECTED_INVOKE]
    assert json.loads(world.lam.calls[0]["Payload"]) == {"seasons": [SEASON], "source": "scraper"}
    _after_uploads(world)
    (line,) = world.log()
    assert line["invoked"] is True
    assert "Traceback" not in capsys.readouterr().err


def test_a_run_that_uploaded_nothing_and_has_nothing_outstanding_invokes_nothing(
    world: World,
) -> None:
    first = FakeSource([_a(), _b()])
    assert results_sweep.main(["sweep", "--invoke-load"], now=IN_WINDOW, source=first) == 0
    assert len(world.lam.calls) == 1

    again = FakeSource([_a(), _b()])
    assert results_sweep.main(["sweep", "--invoke-load"], now=LATER, source=again) == 0

    assert again.calls == [], "both games are written: nothing is due"
    assert len(world.lam.calls) == 1
    assert world.log()[-1]["invoked"] is False


def test_a_run_with_no_built_files_invokes_nothing(world: World) -> None:
    assert results_sweep.main(["sweep", "--invoke-load"], now=EARLY, source=FakeSource([])) == 0

    assert world.lam.calls == []


def test_a_run_outside_every_window_makes_no_aws_call(world: World) -> None:
    source = FakeSource([_a(), _b()])
    assert results_sweep.main(["sweep", "--invoke-load"], now=OUTSIDE, source=source) == 0

    assert source.calls == []
    assert world.services == []
    assert world.lam.calls == []


def test_each_run_that_uploads_a_change_invokes_again(world: World) -> None:
    first = FakeSource([_a(), _b("in_progress")])
    assert results_sweep.main(["sweep", "--invoke-load"], now=IN_WINDOW, source=first) == 0
    assert world.stored() == [A_ID]
    assert world.lam.calls == [EXPECTED_INVOKE]

    second = FakeSource([_a(), _b()])
    assert results_sweep.main(["sweep", "--invoke-load"], now=LATER, source=second) == 0

    assert world.stored() == [A_ID, B_ID]
    assert world.lam.calls == [EXPECTED_INVOKE, EXPECTED_INVOKE]


def test_a_failed_upload_invokes_nothing_and_the_next_run_invokes(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    def refuse(method: str, text: str) -> BaseException | None:
        if method == "upload_file" or SCRAPER_PREFIX in text:
            return UnauthorizedSSOTokenError()
        return None

    world.s3.fail = refuse
    first = FakeSource([_a(), _b()])
    assert results_sweep.main(["sweep", "--invoke-load"], now=IN_WINDOW, source=first) == 4
    assert world.lam.calls == []

    world.s3.fail = lambda method, text: None
    assert results_sweep.main(["sweep", "--invoke-load"], now=LATER, source=FakeSource([])) == 0

    assert world.keys(SCRAPER_PREFIX) == {f"{SCRAPER_PREFIX}{n}" for n in FIVE}
    assert world.lam.calls == [EXPECTED_INVOKE]
    capsys.readouterr()


# ------------------------------------------------------------------ a failed invoke


INVOKE_ERRORS = [
    ClientError(
        {"Error": {"Code": "ResourceNotFoundException", "Message": "Function not found"}},
        "Invoke",
    ),
    ClientError({"Error": {"Code": "TooManyRequestsException", "Message": "Rate"}}, "Invoke"),
    ClientError({"Error": {"Code": "AccessDeniedException", "Message": "denied"}}, "Invoke"),
    ClientError({"Error": {"Code": "ExpiredToken", "Message": "expired"}}, "Invoke"),
    NoCredentialsError(),
    SSOTokenLoadError(error_msg="the SSO token has expired"),
    UnauthorizedSSOTokenError(),
    TokenRetrievalError(provider="sso", error_msg="the SSO token has expired"),
]
INVOKE_ERROR_IDS = [
    "not-found",
    "throttled",
    "denied",
    "expired-token",
    "no-credentials",
    "sso-load",
    "sso-unauthorized",
    "token-retrieval",
]


@pytest.mark.parametrize("error", INVOKE_ERRORS, ids=INVOKE_ERROR_IDS)
def test_a_failed_invoke_exits_4_keeps_the_files_and_the_next_run_invokes_again(
    world: World, capsys: pytest.CaptureFixture[str], error: BaseException
) -> None:
    world.lam.fail = error
    first = FakeSource([_a(), _b()])

    assert results_sweep.main(["sweep", "--invoke-load"], now=IN_WINDOW, source=first) == 4

    err = capsys.readouterr().err
    assert "Traceback" not in err
    _one_line(err)
    assert len(world.lam.calls) == 1
    assert world.stored() == [A_ID, B_ID]
    for name in FIVE:
        assert world.out(name).is_file(), f"{name} was not kept"
    assert world.keys(SCRAPER_PREFIX) == {f"{SCRAPER_PREFIX}{n}" for n in FIVE}
    assert (world.data_dir / "uploaded.json").is_file()
    assert not (world.data_dir / "run.lock").exists()
    assert len(world.log()) == 1, "the run's sweep line is still logged"

    world.lam.fail = None
    second = FakeSource([_a(), _b()])
    assert results_sweep.main(["sweep", "--invoke-load"], now=LATER, source=second) == 0

    assert second.calls == []
    uploads = [e for e in world.events if e[:2] == ("s3", "upload_file")]
    assert len(uploads) == len(FIVE), "the second run uploaded nothing"
    assert world.lam.calls == [EXPECTED_INVOKE, EXPECTED_INVOKE]
    assert world.log()[-1]["invoked"] is True

    third = FakeSource([])
    assert results_sweep.main(["sweep", "--invoke-load"], now=LATEST, source=third) == 0

    assert len(world.lam.calls) == 2, "nothing outstanding after the retried invoke"


def test_an_invoke_outstanding_from_a_sweep_is_retried_by_the_recheck(world: World) -> None:
    world.lam.fail = ClientError({"Error": {"Code": "ServiceException", "Message": "x"}}, "Invoke")
    first = FakeSource([_a(), _b()])
    assert results_sweep.main(["sweep", "--invoke-load"], now=IN_WINDOW, source=first) == 4

    world.lam.fail = None
    assert results_sweep.main(["recheck", "--invoke-load"], now=RECHECK, source=FakeSource([])) == 0

    assert world.lam.calls == [EXPECTED_INVOKE, EXPECTED_INVOKE]


# ------------------------------------------------------------------ the key


def test_the_key_and_aws_secret_are_never_printed_or_written(
    world: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The real adapter over a fake opener, the key set: a sweep whose
    invoke fails, then one that invokes."""
    monkeypatch.setenv(KEY_VARIABLE, SECRET)
    clock = FakeClock()
    opener = FakeOpener([FakeResponse(page([_a(), _b()]))], clock)

    def from_environment(cls: type[BalldontlieSource]) -> BalldontlieSource:
        return cls(
            os.environ[KEY_VARIABLE],
            opener=opener,
            limiter=RateLimiter(clock=clock, sleep=clock.sleep),
        )

    monkeypatch.setattr(BalldontlieSource, "from_environment", classmethod(from_environment))
    world.lam.fail = ClientError({"Error": {"Code": "AccessDenied", "Message": "no"}}, "Invoke")

    codes = [results_sweep.main(["sweep", "--invoke-load"], now=IN_WINDOW)]
    world.lam.fail = None
    codes.append(results_sweep.main(["sweep", "--invoke-load"], now=LATER))

    assert codes == [4, 0]
    assert len(opener.requests) == 1
    out, err = capsys.readouterr()
    for secret in (SECRET, AWS_SECRET):
        assert secret not in out
        assert secret not in err
        for call in world.lam.calls:
            assert secret.encode() not in call["Payload"]
        for path in world.data_dir.rglob("*"):
            if path.is_file():
                assert secret.encode() not in path.read_bytes(), f"a secret is in {path}"


# ------------------------------------------------------------------ the argument


@pytest.mark.parametrize("argv", [["sweep", "--invoke-load"], ["recheck", "--invoke-load"]])
def test_both_commands_accept_the_switch(world: World, argv: list[str]) -> None:
    now = IN_WINDOW if argv[0] == "sweep" else RECHECK
    assert results_sweep.main(argv, now=now, source=FakeSource([_a(), _b()])) == 0


def test_recheck_accepts_the_switch_with_a_date(world: World) -> None:
    argv = ["recheck", "--date", "2027-01-16", "--invoke-load"]
    later = datetime(2027, 1, 25, 15, 0, tzinfo=UTC)

    assert results_sweep.main(argv, now=later, source=FakeSource([_a(), _b()])) == 0

    assert world.lam.calls == [EXPECTED_INVOKE]

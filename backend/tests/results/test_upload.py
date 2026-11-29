"""Tests for app.results.upload, the scraper's schedule download and upload
(EVENTS-021, .ai/tasks/EVENTS-021/task.json).

- `download_schedule(s3, bucket, season, dest_dir) -> Path` fetches
  `nba-eoin/<schedule file>` to a temporary file and replaces the local copy
  `dest_dir/<schedule file>` only on success.
- `upload_season(s3, bucket, out_dir, season, uploaded_path) -> list[str]`
  runs app.events.upload_check.check_upload, then upload_file to
  `nba-scraper/<name>`, for Games.csv, PlayerStatistics.csv,
  TeamStatistics.csv, Players.csv and the schedule copy, in that order,
  skipping a file whose sha256 equals the one recorded in `uploaded_path`
  after its last upload. A rejection uploads nothing further and raises
  UploadRejected. It returns the names it uploaded, in order.

S3 is moto, wrapped to record each upload_file key. No real AWS: fake
credentials, no profile.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import boto3
import pytest
from botocore.exceptions import ClientError
from moto import mock_aws

from app.events.upload_check import UploadRejected
from app.results.csv_writer import (
    GAMES_HEADER,
    PLAYER_STATS_HEADER,
    PLAYERS_HEADER,
    TEAM_STATS_HEADER,
    schedule_copy_name,
)
from app.results.upload import (
    SCHEDULE_PREFIX,
    SCRAPER_PREFIX,
    download_schedule,
    upload_season,
)
from tests.results.support import SCHEDULE_HEADER, schedule_csv_row

BUCKET = "fanwire-sports-data-test"
REGION = "ca-central-1"
SEASON = "2026-27"
SCHEDULE = schedule_copy_name(SEASON)  # LeagueSchedule26_27.csv
ORDER = ("Games.csv", "PlayerStatistics.csv", "TeamStatistics.csv", "Players.csv", SCHEDULE)


class RecordingS3:
    """The moto client, recording every upload_file key in order. `fail`
    maps a method name to an exception its next call raises."""

    def __init__(self, client: Any) -> None:
        self._client = client
        self.uploads: list[str] = []
        self.fail: dict[str, BaseException] = {}

    def upload_file(self, *args: Any, **kwargs: Any) -> Any:
        key = kwargs["Key"] if "Key" in kwargs else args[2]
        if "upload_file" in self.fail:
            raise self.fail.pop("upload_file")
        self.uploads.append(key)
        return self._client.upload_file(*args, **kwargs)

    def __getattr__(self, name: str) -> Any:
        method = getattr(self._client, name)
        if name in self.fail:
            error = self.fail.pop(name)

            def failing(*args: Any, **kwargs: Any) -> Any:
                raise error

            return failing
        return method


@pytest.fixture()
def s3(monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    monkeypatch.setenv("AWS_DEFAULT_REGION", REGION)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    with mock_aws():
        client = boto3.client("s3", region_name=REGION)
        client.create_bucket(
            Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": REGION}
        )
        yield RecordingS3(client)


def _csv(header: Sequence[str], rows: list[dict[str, str]]) -> bytes:
    text = io.StringIO()
    writer = csv.DictWriter(text, fieldnames=list(header), restval="", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return text.getvalue().encode("utf-8")


def _games(count: int) -> bytes:
    rows = [
        {"gameId": str(22600001 + n), "homeScore": "110", "awayScore": str(100 + n)}
        for n in range(count)
    ]
    return _csv(GAMES_HEADER, rows)


def _schedule_bytes(count: int = 2) -> bytes:
    rows = [schedule_csv_row(22600001 + n, f"2027-01-{16 + n:02d} 19:00:00") for n in range(count)]
    return _csv(SCHEDULE_HEADER, rows)


@pytest.fixture()
def out_dir(tmp_path: Path) -> Path:
    """write_season's five files for one game, as the sweep leaves them."""
    directory = tmp_path / "data" / "out" / SEASON
    directory.mkdir(parents=True)
    (directory / "Games.csv").write_bytes(_games(1))
    (directory / "PlayerStatistics.csv").write_bytes(_csv(PLAYER_STATS_HEADER, []))
    (directory / "TeamStatistics.csv").write_bytes(
        _csv(TEAM_STATS_HEADER, [{"gameId": "22600001"}, {"gameId": "22600001"}])
    )
    (directory / "Players.csv").write_bytes(_csv(PLAYERS_HEADER, []))
    (directory / SCHEDULE).write_bytes(_schedule_bytes())
    return directory


@pytest.fixture()
def uploaded_path(tmp_path: Path) -> Path:
    return tmp_path / "data" / "uploaded.json"


def _body(s3: RecordingS3, key: str) -> bytes:
    return s3._client.get_object(Bucket=BUCKET, Key=key)["Body"].read()


def _keys(s3: RecordingS3) -> set[str]:
    listed = s3._client.list_objects_v2(Bucket=BUCKET)
    return {o["Key"] for o in listed.get("Contents", [])}


def _upload(s3: RecordingS3, out_dir: Path, uploaded_path: Path) -> list[str]:
    return upload_season(s3, BUCKET, out_dir, SEASON, uploaded_path)


def test_the_prefixes() -> None:
    assert SCRAPER_PREFIX == "nba-scraper/"
    assert SCHEDULE_PREFIX == "nba-eoin/"


# ---------------------------------------------------------------- download_schedule


def test_download_schedule_replaces_the_local_copy(s3, tmp_path) -> None:
    dest_dir = tmp_path / "data" / "schedule"
    dest_dir.mkdir(parents=True)
    (dest_dir / SCHEDULE).write_bytes(_schedule_bytes(1))
    fresh = _schedule_bytes(3)
    s3._client.put_object(Bucket=BUCKET, Key=f"nba-eoin/{SCHEDULE}", Body=fresh)

    path = download_schedule(s3, BUCKET, SEASON, dest_dir)

    assert path == dest_dir / SCHEDULE
    assert path.read_bytes() == fresh
    assert sorted(p.name for p in dest_dir.iterdir()) == [SCHEDULE]


def test_download_schedule_writes_a_first_copy(s3, tmp_path) -> None:
    dest_dir = tmp_path / "schedule"
    dest_dir.mkdir()
    fresh = _schedule_bytes()
    s3._client.put_object(Bucket=BUCKET, Key=f"nba-eoin/{SCHEDULE}", Body=fresh)

    assert download_schedule(s3, BUCKET, SEASON, dest_dir).read_bytes() == fresh


def test_download_schedule_reads_only_the_nba_eoin_copy(s3, tmp_path) -> None:
    dest_dir = tmp_path / "schedule"
    dest_dir.mkdir()
    s3._client.put_object(Bucket=BUCKET, Key=f"nba-scraper/{SCHEDULE}", Body=_schedule_bytes())
    s3._client.put_object(Bucket=BUCKET, Key=SCHEDULE, Body=_schedule_bytes())

    with pytest.raises(ClientError):
        download_schedule(s3, BUCKET, SEASON, dest_dir)


def test_a_failed_download_leaves_the_local_copy_as_it_was(s3, tmp_path) -> None:
    dest_dir = tmp_path / "schedule"
    dest_dir.mkdir()
    old = _schedule_bytes(1)
    (dest_dir / SCHEDULE).write_bytes(old)

    with pytest.raises(ClientError):
        download_schedule(s3, BUCKET, SEASON, dest_dir)

    assert (dest_dir / SCHEDULE).read_bytes() == old
    assert sorted(p.name for p in dest_dir.iterdir()) == [SCHEDULE]


def test_a_denied_download_leaves_the_local_copy_as_it_was(s3, tmp_path) -> None:
    dest_dir = tmp_path / "schedule"
    dest_dir.mkdir()
    old = _schedule_bytes(1)
    (dest_dir / SCHEDULE).write_bytes(old)
    s3._client.put_object(Bucket=BUCKET, Key=f"nba-eoin/{SCHEDULE}", Body=_schedule_bytes(3))
    denied = ClientError({"Error": {"Code": "AccessDenied", "Message": "denied"}}, "GetObject")
    s3.fail = {"download_file": denied, "get_object": denied, "download_fileobj": denied}

    with pytest.raises(ClientError):
        download_schedule(s3, BUCKET, SEASON, dest_dir)

    assert (dest_dir / SCHEDULE).read_bytes() == old
    assert sorted(p.name for p in dest_dir.iterdir()) == [SCHEDULE]


# ---------------------------------------------------------------- upload_season


def test_a_first_upload_sends_the_five_files_in_order(s3, out_dir, uploaded_path) -> None:
    names = _upload(s3, out_dir, uploaded_path)

    assert names == list(ORDER)
    assert s3.uploads == [f"nba-scraper/{name}" for name in ORDER]
    for name in ORDER:
        assert _body(s3, f"nba-scraper/{name}") == (out_dir / name).read_bytes()
    assert uploaded_path.is_file()


def test_a_second_run_uploads_nothing(s3, out_dir, uploaded_path) -> None:
    _upload(s3, out_dir, uploaded_path)
    s3.uploads.clear()

    assert _upload(s3, out_dir, uploaded_path) == []
    assert s3.uploads == []


def test_a_grown_games_file_uploads_only_it(s3, out_dir, uploaded_path) -> None:
    _upload(s3, out_dir, uploaded_path)
    s3.uploads.clear()
    (out_dir / "Games.csv").write_bytes(_games(2))

    assert _upload(s3, out_dir, uploaded_path) == ["Games.csv"]
    assert s3.uploads == ["nba-scraper/Games.csv"]
    assert _body(s3, "nba-scraper/Games.csv") == _games(2)


def test_a_rejection_uploads_nothing_further_and_raises(s3, out_dir, uploaded_path) -> None:
    bigger = _csv(PLAYER_STATS_HEADER, [{"gameId": "1"}] * 50)
    s3._client.put_object(Bucket=BUCKET, Key="nba-scraper/PlayerStatistics.csv", Body=bigger)

    with pytest.raises(UploadRejected) as raised:
        _upload(s3, out_dir, uploaded_path)

    assert str(raised.value).startswith("PlayerStatistics.csv rejected, ")
    assert s3.uploads == ["nba-scraper/Games.csv"]
    assert _body(s3, "nba-scraper/PlayerStatistics.csv") == bigger
    assert _keys(s3) == {"nba-scraper/Games.csv", "nba-scraper/PlayerStatistics.csv"}


def test_a_rejected_file_is_not_recorded_as_uploaded(s3, out_dir, uploaded_path) -> None:
    bigger = _csv(PLAYER_STATS_HEADER, [{"gameId": "1"}] * 50)
    s3._client.put_object(Bucket=BUCKET, Key="nba-scraper/PlayerStatistics.csv", Body=bigger)
    with pytest.raises(UploadRejected):
        _upload(s3, out_dir, uploaded_path)
    s3._client.delete_object(Bucket=BUCKET, Key="nba-scraper/PlayerStatistics.csv")
    s3.uploads.clear()

    names = _upload(s3, out_dir, uploaded_path)

    assert names[-4:] == list(ORDER[1:])
    assert (
        _body(s3, "nba-scraper/PlayerStatistics.csv")
        == (out_dir / "PlayerStatistics.csv").read_bytes()
    )


def test_a_failed_upload_is_retried_by_the_next_run(s3, out_dir, uploaded_path) -> None:
    s3.fail["upload_file"] = ClientError(
        {"Error": {"Code": "AccessDenied", "Message": "denied"}}, "PutObject"
    )
    with pytest.raises(ClientError):
        _upload(s3, out_dir, uploaded_path)
    assert _keys(s3) == set()

    assert _upload(s3, out_dir, uploaded_path) == list(ORDER)
    assert len(_keys(s3)) == 5


def test_a_bucket_copy_is_checked_before_it_is_replaced(s3, out_dir, uploaded_path) -> None:
    """The check runs against the bucket's copy even for a file never
    uploaded from here: a smaller Games.csv never replaces a bigger one."""
    s3._client.put_object(Bucket=BUCKET, Key="nba-scraper/Games.csv", Body=_games(5))

    with pytest.raises(UploadRejected) as raised:
        _upload(s3, out_dir, uploaded_path)

    assert "Games.csv rejected, it is smaller than the bucket copy" in str(raised.value)
    assert s3.uploads == []
    assert _body(s3, "nba-scraper/Games.csv") == _games(5)


def test_no_key_is_written_outside_nba_scraper(s3, out_dir, uploaded_path) -> None:
    eoin = _schedule_bytes(4)
    s3._client.put_object(Bucket=BUCKET, Key=f"nba-eoin/{SCHEDULE}", Body=eoin)

    _upload(s3, out_dir, uploaded_path)
    (out_dir / "Games.csv").write_bytes(_games(3))
    _upload(s3, out_dir, uploaded_path)

    assert all(key.startswith("nba-scraper/") for key in s3.uploads)
    assert _keys(s3) == {f"nba-scraper/{name}" for name in ORDER} | {f"nba-eoin/{SCHEDULE}"}
    assert _body(s3, f"nba-eoin/{SCHEDULE}") == eoin

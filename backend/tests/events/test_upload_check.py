"""Tests for app.events.upload_check, the shared upload guard (EVENTS-021,
.ai/tasks/EVENTS-021/task.json).

`check_upload(s3, bucket, key, path, required_columns)` raises
`UploadRejected` unless the local file at `path` may replace the bucket's
object at `key`: it must be non-empty; with an object its header line must
equal the object's and it must not be smaller; with none its header must
carry every required column. The message is
"<file name> rejected, <why>: downloaded <n> bytes, bucket copy <m|none> bytes".

Absence is decided by a listing (`list_objects_v2(Prefix=key, MaxKeys=1)`
returning exactly that key), never by a HeadObject 404: a prefix-conditioned
ListBucket grant answers a HeadObject on a missing key with 403.

S3 is moto, except for the stub client that proves the absent path needs no
head_object. No real AWS: fake credentials, no profile.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import boto3
import pytest
from botocore.exceptions import ClientError
from moto import mock_aws

from app.events.upload_check import UploadRejected, check_upload

BUCKET = "fanwire-sports-data-test"
REGION = "ca-central-1"
NAME = "Games.csv"
KEY = f"nba-scraper/{NAME}"
REQUIRED = ("gameId", "homeScore", "awayScore")
HEADER = b"gameId,gameDateTimeEst,homeScore,awayScore"
GOOD = HEADER + b"\n22500001,2025-11-01 19:30:00,124,123\n22500002,2025-11-02 19:00:00,110,99\n"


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
        yield client


def _local(tmp_path: Path, data: bytes, name: str = NAME) -> Path:
    path = tmp_path / name
    path.write_bytes(data)
    return path


def _put(s3: Any, data: bytes, key: str = KEY) -> None:
    s3.put_object(Bucket=BUCKET, Key=key, Body=data)


def _body(s3: Any, key: str = KEY) -> bytes:
    return s3.get_object(Bucket=BUCKET, Key=key)["Body"].read()


def _keys(s3: Any) -> set[str]:
    listed = s3.list_objects_v2(Bucket=BUCKET)
    return {o["Key"] for o in listed.get("Contents", [])}


def _rejected(s3: Any, path: Path, key: str = KEY) -> str:
    with pytest.raises(UploadRejected) as raised:
        check_upload(s3, BUCKET, key, path, REQUIRED)
    return str(raised.value)


def test_upload_rejected_is_a_value_error() -> None:
    assert issubclass(UploadRejected, ValueError)


# ----------------------------------------------------------------- the four rejections


def test_an_empty_file_is_rejected_and_the_bucket_copy_is_untouched(s3, tmp_path) -> None:
    _put(s3, GOOD)

    message = _rejected(s3, _local(tmp_path, b""))

    assert message == (
        f"{NAME} rejected, it is empty: downloaded 0 bytes, bucket copy {len(GOOD)} bytes"
    )
    assert _body(s3) == GOOD


def test_an_empty_first_ever_file_is_rejected_naming_no_bucket_copy(s3, tmp_path) -> None:
    message = _rejected(s3, _local(tmp_path, b""))

    assert message == f"{NAME} rejected, it is empty: downloaded 0 bytes, bucket copy none bytes"
    assert _keys(s3) == set()


def test_a_header_unlike_the_bucket_copys_is_rejected(s3, tmp_path) -> None:
    _put(s3, GOOD)
    other = b"gameId,homeScore,awayScore,extra\n" + b"1,2,3,4\n" * 40
    assert len(other) > len(GOOD)

    message = _rejected(s3, _local(tmp_path, other))

    assert message == (
        f"{NAME} rejected, its header differs from the bucket copy's: "
        f"downloaded {len(other)} bytes, bucket copy {len(GOOD)} bytes"
    )
    assert _body(s3) == GOOD


def test_a_crlf_header_equal_to_the_bucket_copys_is_not_a_difference(s3, tmp_path) -> None:
    _put(s3, GOOD.replace(b"\n", b"\r\n"))
    grown = (GOOD + b"22500003,2025-11-03 19:00:00,101,100\n").replace(b"\n", b"\r\n")

    check_upload(s3, BUCKET, KEY, _local(tmp_path, grown), REQUIRED)


def test_a_smaller_file_is_rejected_naming_both_sizes(s3, tmp_path) -> None:
    _put(s3, GOOD)
    smaller = GOOD.rsplit(b"\n", 2)[0] + b"\n"
    assert len(smaller) < len(GOOD)

    message = _rejected(s3, _local(tmp_path, smaller))

    assert message == (
        f"{NAME} rejected, it is smaller than the bucket copy: "
        f"downloaded {len(smaller)} bytes, bucket copy {len(GOOD)} bytes"
    )
    assert _body(s3) == GOOD


def test_a_first_ever_file_lacking_a_required_column_is_rejected_naming_them(s3, tmp_path) -> None:
    data = b"gameId,gameDateTimeEst\n22500001,2025-11-01 19:30:00\n"

    message = _rejected(s3, _local(tmp_path, data))

    assert message == (
        f"{NAME} rejected, its header lacks homeScore, awayScore: "
        f"downloaded {len(data)} bytes, bucket copy none bytes"
    )
    assert _keys(s3) == set()


def test_the_required_columns_are_not_checked_when_an_object_exists(s3, tmp_path) -> None:
    """With a bucket copy the header must equal it; the required columns are
    the no-baseline rule only."""
    old = b"gameId,custom\n1,2\n"
    _put(s3, old)

    check_upload(s3, BUCKET, KEY, _local(tmp_path, old + b"3,4\n"), REQUIRED)


# ----------------------------------------------------------------- accepted


def test_a_grown_file_is_accepted(s3, tmp_path) -> None:
    _put(s3, GOOD)
    grown = GOOD + b"22500003,2025-11-03 19:00:00,101,100\n"

    assert check_upload(s3, BUCKET, KEY, _local(tmp_path, grown), REQUIRED) is None
    assert _body(s3) == GOOD, "the check never writes"


def test_a_same_size_file_with_the_same_header_is_accepted(s3, tmp_path) -> None:
    _put(s3, GOOD)
    same_size = GOOD.replace(b"124,123", b"125,122")
    assert len(same_size) == len(GOOD)

    assert check_upload(s3, BUCKET, KEY, _local(tmp_path, same_size), REQUIRED) is None


def test_a_first_ever_upload_with_the_required_columns_is_accepted(s3, tmp_path) -> None:
    assert check_upload(s3, BUCKET, KEY, _local(tmp_path, GOOD), REQUIRED) is None
    assert _keys(s3) == set()


def test_a_longer_key_under_the_same_prefix_is_not_the_object(s3, tmp_path) -> None:
    """`nba-scraper/Games.csv.bak` matches the listing's prefix but is not the
    key: the key is absent, so the no-baseline rule applies."""
    _put(s3, b"gameId,custom\n" + b"1,2\n" * 100, key=f"{KEY}.bak")

    check_upload(s3, BUCKET, KEY, _local(tmp_path, GOOD), REQUIRED)
    message = _rejected(s3, _local(tmp_path, b"gameId\n1\n"))
    assert "bucket copy none bytes" in message


def test_the_message_names_the_file_not_the_key(s3, tmp_path) -> None:
    name = "LeagueSchedule25_26.csv"
    message = _rejected(s3, _local(tmp_path, b"", name=name), key=f"nba-scraper/{name}")

    assert message.startswith(f"{name} rejected, ")
    assert "nba-scraper/" not in message


# ----------------------------------------------------------------- absence by listing


def _client_error(code: str, operation: str) -> ClientError:
    return ClientError({"Error": {"Code": code, "Message": "Forbidden"}}, operation)


class StubS3:
    """An S3 client whose bucket holds `objects` (key -> bytes). Its
    list_objects_v2 honours Prefix and MaxKeys; head_object on a missing key
    raises 403, as S3 does for a caller whose ListBucket grant carries an
    s3:prefix condition. Every call is recorded."""

    def __init__(self, objects: dict[str, bytes] | None = None) -> None:
        self.objects = dict(objects or {})
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def list_objects_v2(self, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(("list_objects_v2", kwargs))
        prefix = kwargs.get("Prefix", "")
        keys = sorted(k for k in self.objects if k.startswith(prefix))
        keys = keys[: kwargs.get("MaxKeys", 1000)]
        listed: dict[str, Any] = {"KeyCount": len(keys), "IsTruncated": False}
        if keys:
            listed["Contents"] = [{"Key": k, "Size": len(self.objects[k])} for k in keys]
        return listed

    def head_object(self, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(("head_object", kwargs))
        key = kwargs["Key"]
        if key not in self.objects:
            raise _client_error("403", "HeadObject")
        return {"ContentLength": len(self.objects[key])}

    def get_object(self, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(("get_object", kwargs))
        key = kwargs["Key"]
        if key not in self.objects:
            raise _client_error("AccessDenied", "GetObject")
        return {"Body": _Body(self.objects[key])}

    def names(self) -> list[str]:
        return [name for name, _ in self.calls]


class _Body:
    """The part of botocore's StreamingBody a reader uses."""

    def __init__(self, data: bytes) -> None:
        self._data = data

    def read(self, *args: Any) -> bytes:
        return self._data

    def iter_lines(self, *args: Any, **kwargs: Any) -> Any:
        return iter(self._data.splitlines())

    def close(self) -> None:
        pass


def test_an_absent_key_is_decided_by_a_listing_without_head_object(tmp_path) -> None:
    stub = StubS3()

    check_upload(stub, BUCKET, KEY, _local(tmp_path, GOOD), REQUIRED)

    assert stub.calls[0] == ("list_objects_v2", {"Bucket": BUCKET, "Prefix": KEY, "MaxKeys": 1})
    assert "head_object" not in stub.names()
    assert "get_object" not in stub.names()


def test_an_absent_key_still_gets_the_no_baseline_rule(tmp_path) -> None:
    stub = StubS3()

    with pytest.raises(UploadRejected) as raised:
        check_upload(stub, BUCKET, KEY, _local(tmp_path, b"gameId\n1\n"), REQUIRED)

    assert "bucket copy none bytes" in str(raised.value)
    assert "head_object" not in stub.names()


def test_a_listed_other_key_is_absence_without_head_object(tmp_path) -> None:
    stub = StubS3({f"{KEY}.bak": b"gameId,custom\n" + b"1,2\n" * 100})

    check_upload(stub, BUCKET, KEY, _local(tmp_path, GOOD), REQUIRED)

    assert "head_object" not in stub.names()


def test_a_listed_key_is_compared_with_the_bucket_copy(tmp_path) -> None:
    stub = StubS3({KEY: GOOD})
    smaller = GOOD.rsplit(b"\n", 2)[0] + b"\n"

    with pytest.raises(UploadRejected) as raised:
        check_upload(stub, BUCKET, KEY, _local(tmp_path, smaller), REQUIRED)

    assert str(raised.value) == (
        f"{NAME} rejected, it is smaller than the bucket copy: "
        f"downloaded {len(smaller)} bytes, bucket copy {len(GOOD)} bytes"
    )
    assert stub.names()[0] == "list_objects_v2"

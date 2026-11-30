"""app.events.upload_check -- the guard before a CSV replaces a bucket copy
(EVENTS-008, shared since EVENTS-021, ADR 0047).

The sports-data bucket is not versioned, so a bad file must never replace a
good copy. Two writers run `check_upload` before every upload: the daily
refresh (app.events.refresh_handler, `nba-eoin/`) and the results scraper on
the PC (app.results.upload, `nba-scraper/`). It imports only the standard
library: the PC must not import the loader's models or kagglehub.

The rules: the file must be non-empty; with an object at the key, its header
line must equal the object's and it must not be smaller; with none, its
header must carry every required column.

Absence is decided by a listing, never by a HeadObject 404: both writers'
ListBucket grants carry an `s3:prefix` condition, which a HeadObject on a
missing key does not satisfy, so S3 would answer it 403.
"""

from __future__ import annotations

import csv
from collections.abc import Sequence
from pathlib import Path
from typing import Any

__all__ = ["UploadRejected", "check_upload"]


class UploadRejected(ValueError):
    """The local file failed the guard; the bucket's copy is untouched."""


def _existing(s3: Any, bucket: str, key: str) -> tuple[int, bytes] | None:
    """(size, first line) of the object at `key`, or None when the listing
    does not return exactly that key."""
    listed = s3.list_objects_v2(Bucket=bucket, Prefix=key, MaxKeys=1)
    if not any(entry["Key"] == key for entry in listed.get("Contents", [])):
        return None
    head = s3.head_object(Bucket=bucket, Key=key)
    body = s3.get_object(Bucket=bucket, Key=key)["Body"]
    try:
        first_line = next(iter(body.iter_lines()), b"")
    finally:
        body.close()
    return head["ContentLength"], first_line.rstrip(b"\r")


def _header(path: Path) -> bytes:
    with path.open("rb") as f:
        return f.readline().rstrip(b"\r\n")


def check_upload(
    s3: Any, bucket: str, key: str, path: Path, required_columns: Sequence[str]
) -> None:
    """Raise UploadRejected unless `path` may replace the object at `key`."""
    name = path.name
    size = path.stat().st_size
    existing = _existing(s3, bucket, key)
    stored = "none" if existing is None else str(existing[0])

    def rejected(why: str) -> UploadRejected:
        return UploadRejected(
            f"{name} rejected, {why}: downloaded {size} bytes, bucket copy {stored} bytes"
        )

    if size == 0:
        raise rejected("it is empty")
    header = _header(path)
    if existing is not None:
        if header != existing[1]:
            raise rejected("its header differs from the bucket copy's")
        if size < existing[0]:
            raise rejected("it is smaller than the bucket copy")
        return
    columns = next(csv.reader([header.decode("utf-8", errors="replace")]), [])
    missing = [column for column in required_columns if column not in columns]
    if missing:
        raise rejected(f"its header lacks {', '.join(missing)}")

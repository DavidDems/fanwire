"""The results scraper's two S3 transfers (EVENTS-021, ADR 0047 decision 6).

`download_schedule` refreshes the season's schedule copy from the refresh's
`nba-eoin/` prefix, which the scraper only reads. `upload_season` puts the
season's five files (app.results.csv_writer.write_season) under the
scraper's own prefix `nba-scraper/`, the same names as `nba-eoin/`, so
SportsDataLoad with `"source": "scraper"` reads them like the dataset's.

Every upload is guarded by app.events.upload_check.check_upload, the
refresh's own guard: the bucket is not versioned, so a bad file must never
replace a good copy. A file whose sha256 equals the one recorded in the
uploaded record after its last upload is skipped; the record is written
after each upload, so a run that fails part-way (an expired sign-in, a
rejection) leaves the rest to the next run.

The go-live switch (EVENTS-022): `invoke_load` invokes SportsDataLoad
asynchronously with `{"seasons": [season], "source": "scraper"}` and then
records, under INVOKED_KEY, the digest of the uploaded files it loaded.
`invoke_outstanding` is true while that differs from the digest of the
files last uploaded: after any upload, and after an invoke that failed
(the PC never learns whether an async load ran, so the next run invokes
again; loads are idempotent).

The clients are passed in: this module never builds one.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from app.events.upload_check import check_upload
from app.results.csv_writer import (
    GAMES_HEADER,
    PLAYER_STATS_HEADER,
    PLAYERS_HEADER,
    TEAM_STATS_HEADER,
    schedule_copy_name,
)
from app.results.ids import SCHEDULE_READ_COLUMNS
from app.results.store import write_atomically

__all__ = [
    "INVOKED_KEY",
    "SCHEDULE_PREFIX",
    "SCRAPER_PREFIX",
    "download_schedule",
    "invoke_load",
    "invoke_outstanding",
    "upload_season",
]

SCRAPER_PREFIX = "nba-scraper/"
SCHEDULE_PREFIX = "nba-eoin/"
#: The uploaded record's entry for the digest the last invoke loaded.
INVOKED_KEY = "invoked"

#: The four dataset files in upload order, with the columns a first-ever
#: upload's header must carry: the writer's own headers.
_DATASET_FILES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Games.csv", GAMES_HEADER),
    ("PlayerStatistics.csv", PLAYER_STATS_HEADER),
    ("TeamStatistics.csv", TEAM_STATS_HEADER),
    ("Players.csv", PLAYERS_HEADER),
)


def download_schedule(s3: Any, bucket: str, season: str, dest_dir: Path) -> Path:
    """Fetch `nba-eoin/<schedule copy>` into `dest_dir` and return its path.
    The download goes to a temporary file beside the copy, which replaces
    the local copy only when it completes; any failure re-raises and leaves
    the local copy as it was."""
    name = schedule_copy_name(season)
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = dest_dir / name
    fd, temporary = tempfile.mkstemp(dir=dest_dir, prefix=f".{name}.", suffix=".tmp")
    os.close(fd)
    try:
        s3.download_file(bucket, f"{SCHEDULE_PREFIX}{name}", temporary)
        os.replace(temporary, target)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return target


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_record(uploaded_path: Path) -> dict[str, str]:
    if not uploaded_path.is_file():
        return {}
    record: dict[str, str] = json.loads(uploaded_path.read_text(encoding="utf-8"))
    return record


def _write_record(uploaded_path: Path, record: dict[str, str]) -> None:
    text = json.dumps(record, sort_keys=True, indent=2) + "\n"
    write_atomically(uploaded_path, text.encode("utf-8"))


def _uploaded_digest(record: dict[str, str]) -> str | None:
    """One digest over every uploaded file's sha256; None before any upload."""
    files = {key: value for key, value in record.items() if key.startswith(SCRAPER_PREFIX)}
    if not files:
        return None
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode("utf-8")).hexdigest()


def invoke_outstanding(uploaded_path: Path) -> bool:
    """True when files were uploaded since the last invoke that succeeded."""
    record = _read_record(uploaded_path)
    digest = _uploaded_digest(record)
    return digest is not None and record.get(INVOKED_KEY) != digest


def invoke_load(lam: Any, function_name: str, season: str, uploaded_path: Path) -> None:
    """Invoke SportsDataLoad for the season's scraper files, asynchronously,
    and record the uploaded digest it loaded. A failed invoke raises and
    records nothing, so it stays outstanding."""
    record = _read_record(uploaded_path)
    digest = _uploaded_digest(record)
    if digest is None:
        raise ValueError(f"nothing is recorded as uploaded in {uploaded_path}")
    lam.invoke(
        FunctionName=function_name,
        InvocationType="Event",
        Payload=json.dumps({"seasons": [season], "source": "scraper"}).encode(),
    )
    record[INVOKED_KEY] = digest
    _write_record(uploaded_path, record)


def upload_season(
    s3: Any, bucket: str, out_dir: Path, season: str, uploaded_path: Path
) -> list[str]:
    """Check and upload the season's five files from `out_dir` to
    `nba-scraper/`, in order, skipping each one unchanged since its last
    upload. Returns the names uploaded. A rejection raises UploadRejected
    and uploads nothing further."""
    record = _read_record(uploaded_path)
    files = (*_DATASET_FILES, (schedule_copy_name(season), SCHEDULE_READ_COLUMNS))
    uploaded: list[str] = []
    for name, required_columns in files:
        path = out_dir / name
        key = f"{SCRAPER_PREFIX}{name}"
        digest = _sha256(path)
        if record.get(key) == digest:
            continue
        check_upload(s3, bucket, key, path, required_columns)
        s3.upload_file(str(path), bucket, key)
        record[key] = digest
        _write_record(uploaded_path, record)
        uploaded.append(name)
    return uploaded

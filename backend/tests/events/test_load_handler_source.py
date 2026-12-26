"""Tests for SportsDataLoad's optional `source` key (EVENTS-021,
.ai/tasks/EVENTS-021/task.json).

The event is `{"seasons": [...]}` or `{"seasons": [...], "source": <str>}`.
The source is looked up in a fixed allowlist, `{"scraper": "nba-scraper/"}`:
a non-string source or one not in it raises InvalidLoadEvent
('"source" must be one of: scraper') before any S3 call or database
connection. With `"source": "scraper"` the four files and each season's
schedule file come from `nba-scraper/` (a missing schedule file is a season
without one, as today) and the loader runs insert-only. Without it the load
reads `nba-eoin/` exactly as today.

S3 is moto; the database is the suite's shared Postgres; the dataset is the
synthetic fixture (tests/fixtures/nba_data/).
"""

from __future__ import annotations

import re
import tempfile
from pathlib import Path
from typing import Any

import boto3
import pytest
from moto import mock_aws

from app.db import Base, make_engine
from app.events import load_handler, nba_history
from tests.clear_tables import clear_tables

_BACKEND_DIR = Path(__file__).resolve().parents[2]
FIXTURE_DIR = _BACKEND_DIR / "tests" / "fixtures" / "nba_data"
FILES = ("Games.csv", "PlayerStatistics.csv", "TeamStatistics.csv", "Players.csv")
SCHEDULE = "LeagueSchedule25_26.csv"
BUCKET = "fanwire-sports-data-test"
REGION = "ca-central-1"
SEASONS = ["2025-26"]
SOURCE_MESSAGE = '"source" must be one of: scraper'


# --------------------------------------------------------------------- helpers


def _aws_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPORTS_DATA_BUCKET", BUCKET)
    monkeypatch.setenv("AWS_DEFAULT_REGION", REGION)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.delenv("AWS_PROFILE", raising=False)


def _no_aws(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make any boto3 client creation fail the test (as test_load_handler.py)."""

    def _refuse(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("the handler called AWS before validating its input")

    monkeypatch.setattr(load_handler.boto3, "client", _refuse)
    monkeypatch.setattr(load_handler.boto3, "resource", _refuse)


def _no_database(monkeypatch: pytest.MonkeyPatch) -> None:
    def _refuse(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("the handler connected to the database before validating its input")

    monkeypatch.setattr(load_handler, "make_engine", _refuse)


class _Recorder:
    """Wraps the moto S3 client the handler creates and records every key it
    downloads."""

    def __init__(self, client: Any) -> None:
        self._client = client
        self.keys: list[str] = []

    def download_file(self, bucket: str, key: str, filename: str, *args: Any, **kw: Any) -> Any:
        self.keys.append(key)
        return self._client.download_file(bucket, key, filename, *args, **kw)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._client, name)


class _LoadSpy:
    """Stands in for load_handler.load_nba_history: records each call's
    keyword arguments and the files it was given, then runs the real loader."""

    def __init__(self) -> None:
        self.kwargs: list[dict[str, Any]] = []
        self.files: list[dict[str, bytes]] = []

    def __call__(self, session: Any, data_dir: Any, seasons: Any = None, **kwargs: Any) -> Any:
        self.kwargs.append(kwargs)
        self.files.append({p.name: p.read_bytes() for p in Path(data_dir).iterdir()})
        return nba_history.load_nba_history(session, data_dir, seasons, **kwargs)


# --------------------------------------------------------------------- fixtures


@pytest.fixture()
def no_db_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Enough configuration that only validation can stop the handler."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://placeholder@localhost/placeholder")
    _aws_env(monkeypatch)


@pytest.fixture()
def engine(postgres_url: str) -> Any:
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield engine
    clear_tables(engine)
    engine.dispose()


@pytest.fixture()
def scratch(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    root = tmp_path / "systemp"
    root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(root))
    return root


@pytest.fixture()
def s3(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, postgres_url: str, engine: Any, scratch: Path
) -> Any:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    _aws_env(monkeypatch)
    with mock_aws():
        client = boto3.client("s3", region_name=REGION)
        client.create_bucket(
            Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": REGION}
        )
        yield client


@pytest.fixture()
def recorder(s3: Any, monkeypatch: pytest.MonkeyPatch) -> _Recorder:
    wrapped = _Recorder(s3)

    def client(name: str, *args: Any, **kwargs: Any) -> Any:
        assert name == "s3", f"the load created a {name} client"
        return wrapped

    monkeypatch.setattr(load_handler.boto3, "client", client)
    return wrapped


@pytest.fixture()
def spy(monkeypatch: pytest.MonkeyPatch) -> _LoadSpy:
    spy = _LoadSpy()
    monkeypatch.setattr(load_handler, "load_nba_history", spy)
    return spy


def _upload(client: Any, prefix: str, names: tuple[str, ...] = (*FILES, SCHEDULE)) -> None:
    for name in names:
        client.upload_file(str(FIXTURE_DIR / name), BUCKET, f"{prefix}{name}")


# ---------------------------------------------------------------- the allowlist


@pytest.mark.parametrize(
    "source",
    ["kaggle", "Scraper", "", "nba-scraper/", 1, None, True, ["scraper"], {"scraper": 1}],
    ids=[
        "unknown",
        "wrong-case",
        "empty",
        "a-prefix",
        "a-number",
        "null",
        "a-bool",
        "a-list",
        "an-object",
    ],
)
def test_a_source_outside_the_allowlist_raises_before_any_aws_call_or_connection(
    no_db_env: None, monkeypatch: pytest.MonkeyPatch, source: Any
) -> None:
    _no_aws(monkeypatch)
    _no_database(monkeypatch)

    with pytest.raises(load_handler.InvalidLoadEvent, match=re.escape(SOURCE_MESSAGE)):
        load_handler.handler({"seasons": SEASONS, "source": source}, None)


@pytest.mark.parametrize(
    "event",
    [
        {"seasons": SEASONS, "source": "scraper", "prefix": "nba-eoin/"},
        {"seasons": SEASONS, "Source": "scraper"},
        {"source": "scraper"},
        {"seasons": [], "source": "scraper"},
        {"seasons": ["2025-26", "2025-26"], "source": "scraper"},
    ],
    ids=["another-key", "wrong-case-key", "no-seasons", "empty-seasons", "duplicate-season"],
)
def test_any_other_bad_event_with_a_source_raises_before_any_aws_call_or_connection(
    no_db_env: None, monkeypatch: pytest.MonkeyPatch, event: dict[str, Any]
) -> None:
    _no_aws(monkeypatch)
    _no_database(monkeypatch)

    with pytest.raises(load_handler.InvalidLoadEvent):
        load_handler.handler(event, None)


def test_the_allowlist_maps_scraper_to_its_prefix() -> None:
    assert load_handler._SOURCES == {"scraper": "nba-scraper/"}
    assert load_handler.DATASET_PREFIX == "nba-eoin/"


# ---------------------------------------------------------------- source: scraper


def test_the_scraper_source_reads_nba_scraper_and_loads_insert_only(
    s3: Any, recorder: _Recorder, spy: _LoadSpy, scratch: Path
) -> None:
    _upload(s3, "nba-scraper/")

    result = load_handler.handler({"seasons": SEASONS, "source": "scraper"}, None)

    assert recorder.keys == [f"nba-scraper/{name}" for name in (*FILES, SCHEDULE)]
    assert spy.kwargs == [{"insert_only": True}]
    assert set(spy.files[0]) == {*FILES, SCHEDULE}
    assert spy.files[0]["Games.csv"] == (FIXTURE_DIR / "Games.csv").read_bytes()
    assert result["seasons"]["2025-26"]["games_loaded"] > 0
    assert list(scratch.iterdir()) == []


def test_the_scraper_source_never_reads_nba_eoin(
    s3: Any, recorder: _Recorder, spy: _LoadSpy, scratch: Path
) -> None:
    _upload(s3, "nba-eoin/")

    with pytest.raises(load_handler.SportsDataLoadFailed) as raised:
        load_handler.handler({"seasons": SEASONS, "source": "scraper"}, None)

    assert "nba-scraper/Games.csv" in str(raised.value)
    assert all(key.startswith("nba-scraper/") for key in recorder.keys)
    assert spy.kwargs == []


def test_a_missing_scraper_schedule_file_is_a_season_without_one(
    s3: Any, recorder: _Recorder, spy: _LoadSpy, scratch: Path
) -> None:
    _upload(s3, "nba-scraper/", FILES)

    result = load_handler.handler({"seasons": SEASONS, "source": "scraper"}, None)

    assert spy.kwargs == [{"insert_only": True}]
    assert SCHEDULE not in spy.files[0]
    assert result["seasons"]["2025-26"]["games_loaded"] > 0


def test_a_scraper_load_returns_the_same_keys_as_a_default_load(
    s3: Any, recorder: _Recorder, spy: _LoadSpy, scratch: Path
) -> None:
    _upload(s3, "nba-eoin/")
    _upload(s3, "nba-scraper/")

    scraper = load_handler.handler({"seasons": SEASONS, "source": "scraper"}, None)
    default = load_handler.handler({"seasons": SEASONS}, None)

    assert set(scraper) == set(default)
    assert set(scraper["seasons"]) == set(default["seasons"]) == set(SEASONS)
    assert set(scraper["seasons"]["2025-26"]) == set(default["seasons"]["2025-26"])
    assert set(scraper["schedules"]) == set(default["schedules"])


# ---------------------------------------------------------------- no source: as today


def test_without_a_source_the_load_reads_nba_eoin_and_is_not_insert_only(
    s3: Any, recorder: _Recorder, spy: _LoadSpy, scratch: Path
) -> None:
    _upload(s3, "nba-eoin/")
    _upload(s3, "nba-scraper/")

    load_handler.handler({"seasons": SEASONS}, None)

    assert recorder.keys == [f"nba-eoin/{name}" for name in (*FILES, SCHEDULE)]
    assert spy.kwargs == [{}], "a default load passes no insert_only, exactly as today"


def test_without_a_source_the_scraper_prefix_is_never_read(
    s3: Any, recorder: _Recorder, spy: _LoadSpy, scratch: Path
) -> None:
    _upload(s3, "nba-scraper/")

    with pytest.raises(load_handler.SportsDataLoadFailed) as raised:
        load_handler.handler({"seasons": SEASONS}, None)

    assert "nba-eoin/Games.csv" in str(raised.value)
    assert all(key.startswith("nba-eoin/") for key in recorder.keys)

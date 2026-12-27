"""Tests for the SportsDataLoaded event the SportsDataLoad Lambda publishes
(EVENTS-024, .ai/tasks/EVENTS-024/task.json).

After every successful load, app.events.load_handler.handler publishes one
`SportsDataLoaded` event on PostEventBus, after the load's transaction has
committed, the advisory lock is released and the temporary directory is gone.
Its detail is `{"seasons": [sorted], "source": "kaggle" | "scraper",
"games_written": sum(games_loaded + games_updated)}` plus the `published_at`
key PostEventBus adds. A publish that raises is logged ("SportsDataLoaded was
not published", reason redacted) and counted (`SportsDataLoadedPublishFailed`,
Fanwire/SportsData, flushed with GamesConflicting) and never fails, rolls back
or changes the load. A failed or locked load publishes nothing.

The bus comes from the module-level seam `load_handler._event_bus()`, which
returns app.dependencies.get_event_bus(). An autouse fixture replaces the seam
in every test here, so no test reaches get_settings()'s cache.

S3 is moto; the database is the suite's shared Postgres; the dataset is the
synthetic fixture (tests/fixtures/nba_data/, seasons 2024-25 and 2025-26).
"""

from __future__ import annotations

import json
import logging
import tempfile
from pathlib import Path
from typing import Any

import boto3
import pytest
from moto import mock_aws
from sqlalchemy import func, select, text

from app import dependencies
from app.db import Base, make_engine, make_session_factory
from app.eventbus import EventBridgePublishError, EventPublisher, PostEventBus
from app.events import load_handler
from app.events.dataset import DatasetError
from app.events.models import Game
from tests.clear_tables import clear_tables

_BACKEND_DIR = Path(__file__).resolve().parents[2]
FIXTURE_DIR = _BACKEND_DIR / "tests" / "fixtures" / "nba_data"
FILES = ("Games.csv", "PlayerStatistics.csv", "TeamStatistics.csv", "Players.csv")
BUCKET = "fanwire-sports-data-test"
REGION = "ca-central-1"
# Deliberately unsorted: the published detail lists them sorted.
SEASONS = ["2025-26", "2024-25"]
SORTED_SEASONS = ["2024-25", "2025-26"]
NOT_PUBLISHED = "SportsDataLoaded was not published"
FAILED_METRIC = "SportsDataLoadedPublishFailed"
RESULT_KEYS = {"teams_created", "players_created", "seasons", "schedules", "lines"}

_PASSWORD = "n0t-a-real-password-LEAKCANARY"
_LEAKY_URL = f"postgresql+psycopg://loader:{_PASSWORD}@127.0.0.1:1/fanwire"

# The real seam, read at import, before any test replaces it. None until the
# implementation defines it.
_ORIGINAL_EVENT_BUS = getattr(load_handler, "_event_bus", None)


# ------------------------------------------------------------- publishers


class _Recording(EventPublisher):
    """Records every put_event as (source, detail_type, decoded detail)."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict[str, Any]]] = []

    def put_event(self, *, source: str, detail_type: str, detail: str) -> None:
        self.calls.append((source, detail_type, json.loads(detail)))


class _Raising(EventPublisher):
    def __init__(self, exc: BaseException) -> None:
        self.exc = exc
        self.attempts = 0

    def put_event(self, *, source: str, detail_type: str, detail: str) -> None:
        self.attempts += 1
        raise self.exc


def _use(monkeypatch: pytest.MonkeyPatch, publisher: EventPublisher) -> None:
    monkeypatch.setattr(load_handler, "_event_bus", lambda: PostEventBus(publisher), raising=False)


# --------------------------------------------------------------- fixtures


@pytest.fixture(autouse=True)
def published(monkeypatch: pytest.MonkeyPatch) -> _Recording:
    """Every test's bus: in memory, recording. raising=False because the seam
    does not exist before EVENTS-024; the tests then fail on what they assert."""
    recording = _Recording()
    _use(monkeypatch, recording)
    return recording


@pytest.fixture()
def engine(postgres_url: str) -> Any:
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield engine
    clear_tables(engine)
    engine.dispose()


@pytest.fixture()
def env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, postgres_url: str, engine: Any) -> str:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    monkeypatch.setenv("SPORTS_DATA_BUCKET", BUCKET)
    monkeypatch.setenv("AWS_DEFAULT_REGION", REGION)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    return postgres_url


@pytest.fixture()
def scratch(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    root = tmp_path / "systemp"
    root.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(root))
    return root


@pytest.fixture()
def s3(env: str) -> Any:
    with mock_aws():
        client = boto3.client("s3", region_name=REGION)
        client.create_bucket(
            Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": REGION}
        )
        yield client


def _upload(client: Any, prefix: str = "nba-eoin/", files: tuple[str, ...] = FILES) -> None:
    for name in files:
        client.upload_file(str(FIXTURE_DIR / name), BUCKET, f"{prefix}{name}")


@pytest.fixture()
def uploaded(s3: Any) -> Any:
    _upload(s3)
    return s3


class _Lines(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture()
def log_lines() -> Any:
    handler = _Lines()
    logger = logging.getLogger(load_handler.logger.name)
    logger.addHandler(handler)
    yield handler
    logger.removeHandler(handler)


# ---------------------------------------------------------------- helpers


def _games(engine: Any) -> int:
    with make_session_factory(engine)() as session:
        return session.scalar(select(func.count()).select_from(Game))


def _written(result: dict[str, Any]) -> int:
    return sum(s["games_loaded"] + s["games_updated"] for s in result["seasons"].values())


def _events(recording: _Recording) -> list[tuple[str, str, dict[str, Any]]]:
    return [call for call in recording.calls if call[1] == "SportsDataLoaded"]


def _emf(captured_out: str) -> list[dict[str, Any]]:
    found = []
    for line in captured_out.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            doc = json.loads(line)
        except ValueError:
            continue
        if isinstance(doc, dict) and "_aws" in doc:
            found.append(doc)
    return found


def _metric_names(doc: dict[str, Any]) -> set[str]:
    return {
        m["Name"] for directive in doc["_aws"]["CloudWatchMetrics"] for m in directive["Metrics"]
    }


def _one_flush(captured_out: str) -> dict[str, Any]:
    """The single EMF document the run flushed, holding both metrics."""
    docs = [d for d in _emf(captured_out) if _metric_names(d) & {"GamesConflicting", FAILED_METRIC}]
    assert len(docs) == 1, f"expected one EMF flush with the load's metrics, saw {docs}"
    doc = docs[0]
    assert {"GamesConflicting", FAILED_METRIC} <= _metric_names(doc), doc
    (directive,) = [
        d
        for d in doc["_aws"]["CloudWatchMetrics"]
        if any(m["Name"] == FAILED_METRIC for m in d["Metrics"])
    ]
    assert directive["Namespace"] == "Fanwire/SportsData"
    (metric,) = [m for m in directive["Metrics"] if m["Name"] == FAILED_METRIC]
    assert metric["Unit"] == "Count"
    return doc


def _value(doc: dict[str, Any], name: str) -> Any:
    value = doc[name]
    return value[0] if isinstance(value, list) else value


def _not_published_records(log_lines: _Lines) -> list[logging.LogRecord]:
    return [r for r in log_lines.records if r.getMessage() == NOT_PUBLISHED]


def _reset(engine: Any) -> None:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


# ---------------------------------------------------------- names and seam


def test_the_detail_type_and_default_source_are_exported_constants() -> None:
    assert getattr(load_handler, "SPORTS_DATA_LOADED", None) == "SportsDataLoaded"
    assert getattr(load_handler, "DEFAULT_LOAD_SOURCE", None) == "kaggle"
    assert "SPORTS_DATA_LOADED" in load_handler.__all__
    assert "DEFAULT_LOAD_SOURCE" in load_handler.__all__


def test_the_bus_seam_returns_the_composition_roots_bus(monkeypatch: pytest.MonkeyPatch) -> None:
    assert callable(_ORIGINAL_EVENT_BUS), "load_handler._event_bus is not defined"
    sentinel = PostEventBus(_Recording())
    monkeypatch.setattr(dependencies, "get_event_bus", lambda: sentinel)
    # Either import style (`dependencies.get_event_bus` or a bare name) is fine.
    monkeypatch.setattr(load_handler, "get_event_bus", lambda: sentinel, raising=False)

    assert _ORIGINAL_EVENT_BUS() is sentinel
    # One composition root: load_handler wires no publisher of its own.
    assert not hasattr(load_handler, "EventBridgePublisher")
    assert not hasattr(load_handler, "InMemoryEventPublisher")


# ------------------------------------------------------------ the event


def test_a_load_publishes_one_event_with_the_exact_detail(
    env: str, uploaded: Any, scratch: Path, published: _Recording
) -> None:
    result = load_handler.handler({"seasons": SEASONS}, None)

    assert len(published.calls) == 1, published.calls
    source, detail_type, detail = published.calls[0]
    assert detail_type == "SportsDataLoaded"
    assert source == PostEventBus.SOURCE == "fanwire"
    assert set(detail) == {"seasons", "source", "games_written", "published_at"}
    assert detail["seasons"] == SORTED_SEASONS
    assert detail["source"] == "kaggle"
    assert detail["games_written"] == _written(result)
    # The return value keeps exactly its keys.
    assert set(result) == RESULT_KEYS


def test_games_written_is_the_loads_games_and_zero_on_an_identical_rerun(
    env: str, engine: Any, uploaded: Any, scratch: Path, published: _Recording
) -> None:
    first = load_handler.handler({"seasons": SEASONS}, None)
    load_handler.handler({"seasons": SEASONS}, None)

    events = _events(published)
    assert len(events) == 2, published.calls
    assert events[0][2]["games_written"] == _written(first) == _games(engine) > 0
    assert events[1][2]["games_written"] == 0


def test_a_scraper_load_publishes_source_scraper(
    s3: Any, scratch: Path, published: _Recording
) -> None:
    _upload(s3, prefix="nba-scraper/")

    result = load_handler.handler({"seasons": ["2025-26"], "source": "scraper"}, None)

    events = _events(published)
    assert len(events) == 1, published.calls
    assert events[0][2]["source"] == "scraper"
    assert events[0][2]["seasons"] == ["2025-26"]
    assert events[0][2]["games_written"] == _written(result) > 0


def test_the_event_is_published_after_the_commit_with_the_lock_free(
    env: str, engine: Any, uploaded: Any, scratch: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[dict[str, Any]] = []

    class _Probe(EventPublisher):
        def put_event(self, *, source: str, detail_type: str, detail: str) -> None:
            with engine.connect() as probe:
                free = probe.execute(
                    text("SELECT pg_try_advisory_lock(:key)"), {"key": load_handler.LOAD_LOCK_KEY}
                ).scalar()
                if free:
                    probe.execute(
                        text("SELECT pg_advisory_unlock(:key)"),
                        {"key": load_handler.LOAD_LOCK_KEY},
                    )
            seen.append(
                {
                    "lock_free": free,
                    "games": _games(engine),
                    "scratch": list(scratch.iterdir()),
                    "games_written": json.loads(detail)["games_written"],
                }
            )

    _use(monkeypatch, _Probe())

    load_handler.handler({"seasons": SEASONS}, None)

    assert len(seen) == 1, "nothing was published"
    assert seen[0]["lock_free"] is True
    assert seen[0]["games"] == seen[0]["games_written"] > 0
    assert seen[0]["scratch"] == []


# ------------------------------------------------- nothing on a failure


def test_a_bad_event_publishes_nothing(published: _Recording) -> None:
    with pytest.raises(load_handler.InvalidLoadEvent):
        load_handler.handler({"seasons": []}, None)

    assert published.calls == []


def test_an_unset_bucket_publishes_nothing(
    env: str, monkeypatch: pytest.MonkeyPatch, published: _Recording
) -> None:
    monkeypatch.delenv("SPORTS_DATA_BUCKET")

    with pytest.raises(load_handler.SportsDataLoadFailed):
        load_handler.handler({"seasons": SEASONS}, None)

    assert published.calls == []


def test_an_unset_database_publishes_nothing(
    env: str, monkeypatch: pytest.MonkeyPatch, published: _Recording
) -> None:
    monkeypatch.delenv("DATABASE_URL")

    with pytest.raises(load_handler.SportsDataLoadFailed):
        load_handler.handler({"seasons": SEASONS}, None)

    assert published.calls == []


def test_a_locked_load_publishes_nothing_and_emits_no_metric(
    env: str, engine: Any, uploaded: Any, scratch: Path, published: _Recording, capsys: Any
) -> None:
    capsys.readouterr()
    with engine.connect() as holder:
        assert holder.execute(
            text("SELECT pg_try_advisory_lock(:key)"), {"key": load_handler.LOAD_LOCK_KEY}
        ).scalar()
        try:
            with pytest.raises(load_handler.SportsDataLoadLocked):
                load_handler.handler({"seasons": SEASONS}, None)
        finally:
            holder.execute(
                text("SELECT pg_advisory_unlock(:key)"), {"key": load_handler.LOAD_LOCK_KEY}
            )

    assert published.calls == []
    docs = _emf(capsys.readouterr().out)
    assert not any(_metric_names(d) & {"GamesConflicting", FAILED_METRIC} for d in docs)


def test_a_missing_object_publishes_nothing(s3: Any, scratch: Path, published: _Recording) -> None:
    _upload(s3, files=FILES[:3])

    with pytest.raises(load_handler.SportsDataLoadFailed):
        load_handler.handler({"seasons": SEASONS}, None)

    assert published.calls == []


def test_a_loader_error_publishes_nothing_and_emits_no_metric(
    env: str,
    uploaded: Any,
    scratch: Path,
    monkeypatch: pytest.MonkeyPatch,
    published: _Recording,
    capsys: Any,
) -> None:
    def broken_load(*args: Any, **kwargs: Any) -> Any:
        raise DatasetError("Games.csv has no homeScore column")

    monkeypatch.setattr(load_handler, "load_nba_history", broken_load)
    capsys.readouterr()

    with pytest.raises(load_handler.SportsDataLoadFailed):
        load_handler.handler({"seasons": SEASONS}, None)

    assert published.calls == []
    docs = _emf(capsys.readouterr().out)
    assert not any(_metric_names(d) & {"GamesConflicting", FAILED_METRIC} for d in docs)


# --------------------------------------------- a publish that fails


@pytest.mark.parametrize(
    "exc",
    [
        RuntimeError("PutEvents is down"),
        EventBridgePublishError("EventBridge PutEvents reported FailedEntryCount=1: []"),
    ],
    ids=["runtime-error", "failed-entry"],
)
def test_a_failed_publish_never_fails_or_changes_the_load(
    env: str,
    engine: Any,
    uploaded: Any,
    scratch: Path,
    monkeypatch: pytest.MonkeyPatch,
    log_lines: _Lines,
    capsys: Any,
    exc: Exception,
) -> None:
    raising = _Raising(exc)
    _use(monkeypatch, raising)
    capsys.readouterr()

    result = load_handler.handler({"seasons": SEASONS}, None)

    assert raising.attempts == 1, "the handler never tried to publish"
    out = capsys.readouterr().out
    # The rows stay.
    assert _games(engine) == _written(result) > 0
    # One error line, its reason the exception's type and (redacted) message.
    (record,) = _not_published_records(log_lines)
    assert record.levelno == logging.ERROR
    assert record.reason == f"{type(exc).__name__}: {exc}"
    # Counted, in the one flush that carries GamesConflicting.
    doc = _one_flush(out)
    assert _value(doc, FAILED_METRIC) == 1
    assert _value(doc, "GamesConflicting") == 0

    # The same load, from an empty database, with a working bus.
    _reset(engine)
    clean = _Recording()
    _use(monkeypatch, clean)
    expected = load_handler.handler({"seasons": SEASONS}, None)

    assert len(_events(clean)) == 1
    assert result == expected
    assert set(result) == RESULT_KEYS


def test_a_bus_that_cannot_be_built_never_fails_the_load(
    env: str,
    engine: Any,
    uploaded: Any,
    scratch: Path,
    monkeypatch: pytest.MonkeyPatch,
    log_lines: _Lines,
    capsys: Any,
) -> None:
    """The brief: the `_event_bus()` call (which builds a boto3 client on
    Lambda) sits inside the same guard as the publish."""
    calls: list[int] = []

    def no_bus() -> PostEventBus:
        calls.append(1)
        raise RuntimeError("You must specify a region.")

    monkeypatch.setattr(load_handler, "_event_bus", no_bus, raising=False)
    capsys.readouterr()

    result = load_handler.handler({"seasons": SEASONS}, None)

    assert calls == [1], "the handler never asked for the bus"
    assert _games(engine) == _written(result) > 0
    (record,) = _not_published_records(log_lines)
    assert record.reason == "RuntimeError: You must specify a region."
    assert _value(_one_flush(capsys.readouterr().out), FAILED_METRIC) == 1


def test_the_failure_metric_is_zero_on_a_clean_publish(
    env: str, uploaded: Any, scratch: Path, published: _Recording, log_lines: _Lines, capsys: Any
) -> None:
    capsys.readouterr()

    load_handler.handler({"seasons": SEASONS}, None)

    doc = _one_flush(capsys.readouterr().out)
    assert _value(doc, FAILED_METRIC) == 0
    assert _value(doc, "GamesConflicting") == 0
    assert _not_published_records(log_lines) == []
    assert len(_events(published)) == 1


def test_a_publish_error_quoting_the_database_url_leaks_no_credential(
    env: str,
    uploaded: Any,
    scratch: Path,
    monkeypatch: pytest.MonkeyPatch,
    log_lines: _Lines,
    caplog: Any,
    capsys: Any,
) -> None:
    url = env
    userinfo = url.split("://", 1)[1].rsplit("@", 1)[0]
    secrets = (_PASSWORD, f"loader:{_PASSWORD}", _LEAKY_URL, url, f"{userinfo}@")
    raising = _Raising(
        RuntimeError(f"could not reach {_LEAKY_URL} (configured {url}), password={_PASSWORD}")
    )
    _use(monkeypatch, raising)
    caplog.set_level(logging.DEBUG)
    capsys.readouterr()

    result = load_handler.handler({"seasons": SEASONS}, None)

    assert raising.attempts == 1, "the handler never tried to publish"
    (record,) = _not_published_records(log_lines)
    assert record.reason.startswith("RuntimeError: ")
    captured = capsys.readouterr()
    records_text = "\n".join(
        r.getMessage() + json.dumps(r.__dict__, default=str) for r in log_lines.records
    )
    for secret in secrets:
        assert secret not in caplog.text, f"log records leaked {secret!r}"
        assert secret not in records_text, f"log record extras leaked {secret!r}"
        assert secret not in captured.out + captured.err, f"stdout/stderr leaked {secret!r}"
        assert secret not in json.dumps(result), f"the return value leaked {secret!r}"

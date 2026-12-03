"""app.events.load_handler.handler -- the SportsDataLoad Lambda (EVENTS-002).

Loads the NBA dataset into the live database. One more command override on
the shared backend image, wired up as infra/lib/app-stack.ts's
`SportsDataLoad` function. The daily `SportsDataRefresh` function
(app.events.refresh_handler) uploads the dataset's CSVs to the sports-data
bucket's `nba-eoin/` prefix and invokes this asynchronously; the human can
still do both by hand and invoke it with `{"seasons": [...]}`
(wiki/CodeContext/Standards/build-deployment.md "Load sports data").

What it does, in order, and why:

1. **Validates the event before anything else.** `seasons`, a non-empty
   list of distinct "YYYY-YY" seasons from 2003-04 on
   (app.events.nba_history.validate_seasons, the loader's own rule).
   Required, by the human's decision (2026-10-14): a full reload is asked
   for on purpose, every season listed. One optional key more, `source`
   (EVENTS-021), from the fixed allowlist _SOURCES: `"scraper"` reads the
   results scraper's `nba-scraper/` prefix and loads insert-only (stored
   games are left as they are; ADR 0047, Kaggle owns everything but the
   final score). A bad event raises InvalidLoadEvent before any S3 call or
   database connection.
2. **Reads its configuration at invocation time** (`Settings()` directly,
   as app.migrate does): an unset SPORTS_DATA_BUCKET or DATABASE_URL fails
   fast, still before AWS is called.
3. **Takes a Postgres advisory lock** (LOAD_LOCK_KEY, distinct from
   app.migrate's) for the whole load. The AWS CLI retries an invocation when
   its read timeout fires (60 s by default), which starts a second load next
   to the first; `pg_try_advisory_lock` makes that second one fail fast with
   SportsDataLoadLocked, writing nothing.
4. **Downloads exactly the four files** the loader reads (from `nba-eoin/`,
   or the source's prefix) into a new
   temporary directory (1024 MB of ephemeral storage; the files are ~440 MB),
   and, for each season in the event, its LeagueSchedule<YY>_<YY>.csv
   (EVENTS-014). A schedule key that does not exist (S3 404 / NoSuchKey) is
   a season with no schedule file, never a failure; any other S3 error fails
   the load like a missing dataset file. It runs load_nba_history -- one
   transaction, so a failure leaves the database as it was -- and removes
   the directory whether it succeeds or not.
5. **Returns the report** as plain JSON data, and logs one line per season.
   A stored game whose teams or score disagree with the dataset is left as
   stored (EVENTS-008): each season's `games_conflicting` lists them, one
   warning is logged per conflict, and the CloudWatch EMF metric
   `GamesConflicting` (namespace Fanwire/SportsData, Count) carries the run's
   total, 0 when there are none, so an alarm can watch it.
6. **Publishes `SportsDataLoaded`** on PostEventBus (EVENTS-024), once, after
   the load has committed, the lock is released and the directory is gone:
   `{"seasons": [...], "source": "kaggle" | "scraper", "games_written": n}`,
   n being the games loaded plus updated (0 is still published). It is what
   PredictionsBatch settles on. A publish that fails is logged, redacted,
   and counted (`SportsDataLoadedPublishFailed`, 0 on success, flushed with
   GamesConflicting); it never fails or changes the committed load, and the
   next daily run is the safety net.

**It raises on failure**, never returns an error value: the Lambda console
shows a returned `{"ok": false}` as a successful invocation. **It never
emits the database URL**: every failure is re-raised `from None` with its
message passed through app.migrate.redact, because Lambda prints an
unhandled exception's whole cause chain to CloudWatch and drivers put the
connect string in their messages (app.migrate's docstring has the detail).
"""

from __future__ import annotations

import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Any

import boto3  # type: ignore[import-untyped]  # no boto3 stubs/py.typed marker installed
from aws_lambda_powertools import Logger, Metrics
from aws_lambda_powertools.metrics import MetricUnit
from botocore.exceptions import ClientError  # type: ignore[import-untyped]
from pydantic import ValidationError
from sqlalchemy import Engine
from sqlalchemy import text as sql_text

from app.db import make_engine, make_session_factory
from app.dependencies import get_event_bus
from app.eventbus import PostEventBus
from app.events.dataset import DatasetError
from app.events.nba_history import LoadReport, load_nba_history, validate_seasons
from app.events.schedule import schedule_file_name
from app.migrate import redact
from app.settings import Settings

__all__ = [
    "DATASET_FILES",
    "DATASET_PREFIX",
    "DEFAULT_LOAD_SOURCE",
    "LOAD_LOCK_KEY",
    "SPORTS_DATA_LOADED",
    "InvalidLoadEvent",
    "LoadReport",
    "SportsDataLoadFailed",
    "SportsDataLoadLocked",
    "handler",
]

logger = Logger()
metrics = Metrics(namespace="Fanwire/SportsData")

#: Key for the `pg_try_advisory_lock` that serializes loads. Pinned, like
#: app.migrate.MIGRATION_LOCK_KEY, and different from it: a load and a
#: migration are different work and must not exclude each other by accident.
LOAD_LOCK_KEY = 8_315_402_771_002

#: The bucket prefix the function may read (its one S3 grant) and the four
#: files the loader needs there. The dataset's other files are never fetched.
DATASET_PREFIX = "nba-eoin/"
DATASET_FILES = ("Games.csv", "PlayerStatistics.csv", "TeamStatistics.csv", "Players.csv")

#: The optional event key `source`: each allowed value and the prefix it
#: reads, holding the same five names as DATASET_PREFIX. A source's load is
#: insert-only.
_SOURCES = {"scraper": "nba-scraper/"}

#: The detail-type of the event a successful load publishes (step 6), owned
#: here beside its one publish call, like app.posts.facade.POST_CREATED.
SPORTS_DATA_LOADED = "SportsDataLoaded"

#: The event's "source" when the load named none: the Kaggle dataset.
DEFAULT_LOAD_SOURCE = "kaggle"


class InvalidLoadEvent(ValueError):
    """The event is not `{"seasons": ["YYYY-YY", ...]}`, optionally with an
    allowed "source". Nothing was called."""


class SportsDataLoadFailed(RuntimeError):
    """The load did not complete; the database is as it was."""


class SportsDataLoadLocked(SportsDataLoadFailed):
    """Another load holds the advisory lock, so this one did not run."""


def _source(event: dict[str, Any]) -> str | None:
    """The event's source, or None when it names none."""
    if "source" not in event:
        return None
    source = event["source"]
    if not isinstance(source, str) or source not in _SOURCES:
        raise InvalidLoadEvent(f'"source" must be one of: {", ".join(sorted(_SOURCES))}')
    return source


def _seasons(event: Any) -> list[str]:
    if (
        not isinstance(event, dict)
        or "seasons" not in event
        or not set(event) <= {"seasons", "source"}
    ):
        raise InvalidLoadEvent(
            'the event must be {"seasons": ["YYYY-YY", ...]}, optionally with "source", '
            "and nothing else"
        )
    seasons = event["seasons"]
    if (
        not isinstance(seasons, list)
        or not seasons
        or not all(isinstance(season, str) for season in seasons)
    ):
        raise InvalidLoadEvent('"seasons" must be a non-empty list of "YYYY-YY" strings')
    if len(set(seasons)) != len(seasons):
        raise InvalidLoadEvent('"seasons" lists a season more than once')
    try:
        validate_seasons(seasons)
    except DatasetError as exc:
        raise InvalidLoadEvent(str(exc)) from None
    return sorted(seasons)


def _config() -> tuple[str, str]:
    """(bucket, database URL), read now rather than cached."""
    try:
        settings = Settings()
    except ValidationError:
        # The validation error would quote the inputs it did get; it is not
        # chained, and only the missing name is reported.
        raise SportsDataLoadFailed(
            "the database is not configured: set DATABASE_URL or DATABASE_SECRET_ARN"
        ) from None
    if not settings.sports_data_bucket:
        raise SportsDataLoadFailed("SPORTS_DATA_BUCKET is not set")
    return settings.sports_data_bucket, settings.database_url


@contextmanager
def _load_lock(engine: Engine) -> Iterator[None]:
    """Hold LOAD_LOCK_KEY for the block, on a connection of its own. A
    session-level lock: released explicitly, and by the connection closing
    if the process dies first. Same pattern as app.migrate's lock."""
    with engine.connect() as conn:
        acquired = conn.execute(
            sql_text("SELECT pg_try_advisory_lock(:key)"), {"key": LOAD_LOCK_KEY}
        ).scalar()
        if not acquired:
            raise SportsDataLoadLocked(
                f"a sports data load is already running (advisory lock {LOAD_LOCK_KEY} is held); "
                "this one did not run"
            )
        try:
            yield
        finally:
            conn.execute(sql_text("SELECT pg_advisory_unlock(:key)"), {"key": LOAD_LOCK_KEY})


#: How S3 says a key does not exist: download_file's HeadObject gives "404",
#: GetObject "NoSuchKey".
_NOT_FOUND_CODES = frozenset({"404", "NoSuchKey", "NotFound"})


def _not_found(exc: Exception) -> bool:
    return isinstance(exc, ClientError) and exc.response.get("Error", {}).get("Code") in (
        _NOT_FOUND_CODES
    )


def _download(bucket: str, prefix: str, data_dir: Path, seasons: list[str]) -> None:
    s3 = boto3.client("s3")
    schedules = [schedule_file_name(season) for season in seasons]
    for name in (*DATASET_FILES, *schedules):
        key = f"{prefix}{name}"
        try:
            s3.download_file(bucket, key, str(data_dir / name))
        except Exception as exc:  # named, then re-raised below
            if name in schedules and _not_found(exc):
                # No schedule file for that season: the loader reports it.
                (data_dir / name).unlink(missing_ok=True)
                continue
            raise DatasetError(f"s3://{bucket}/{key} could not be downloaded: {exc}") from exc


def _event_bus() -> PostEventBus:
    """The bus from the one composition root; tests replace this seam."""
    return get_event_bus()


def _as_data(report: LoadReport) -> dict[str, Any]:
    return {
        "teams_created": report.teams_created,
        "players_created": report.players_created,
        "seasons": {season: asdict(counts) for season, counts in report.seasons.items()},
        "schedules": {season: asdict(found) for season, found in report.schedules.items()},
        "lines": report.lines(),
    }


def handler(event: Any, context: Any) -> dict[str, Any]:
    """Load the requested seasons and return the loader's report.

    Raises InvalidLoadEvent for a bad event, SportsDataLoadLocked when
    another load is running, and SportsDataLoadFailed for anything else.
    """
    seasons = _seasons(event)
    source = _source(event)
    bucket, database_url = _config()

    logger.info("loading sports data", extra={"seasons": seasons, "source": source})
    engine = make_engine(database_url)
    try:
        with (
            _load_lock(engine),
            tempfile.TemporaryDirectory(prefix="sports-data-") as data_dir,
        ):
            if source is None:
                _download(bucket, DATASET_PREFIX, Path(data_dir), seasons)
                with make_session_factory(engine)() as session:
                    report = load_nba_history(session, data_dir, seasons)
            else:
                _download(bucket, _SOURCES[source], Path(data_dir), seasons)
                with make_session_factory(engine)() as session:
                    report = load_nba_history(session, data_dir, seasons, insert_only=True)
    except SportsDataLoadLocked as exc:
        reason = redact(str(exc), database_url)
        logger.error("sports data load did not run", extra={"reason": reason})
        raise SportsDataLoadLocked(reason) from None
    # Blind on purpose: anything the driver, boto3 or the loader raises may
    # carry the connect string, so all of it is redacted and re-raised.
    except Exception as exc:  # noqa: BLE001
        reason = f"{type(exc).__name__}: {redact(str(exc), database_url)}"
        logger.error("sports data load failed", extra={"reason": reason})
        raise SportsDataLoadFailed(f"sports data load failed -- {reason}") from None
    finally:
        engine.dispose()

    result = _as_data(report)
    for line in result["lines"]:
        logger.info(line)
    conflicts = [c for counts in report.seasons.values() for c in counts.games_conflicting]
    for conflict in conflicts:
        logger.warning(
            f"game {conflict.nba_game_id} conflicts with the dataset and was left as stored",
            extra=asdict(conflict),
        )
    metrics.add_metric(name="GamesConflicting", unit=MetricUnit.Count, value=len(conflicts))

    # After the commit and outside the lock: a failed publish is the next
    # daily run's to recover, never a reason to fail the load. Blind for the
    # same reason as the load's except; building the bus is inside it too.
    failed = 0
    try:
        _event_bus().publish(
            SPORTS_DATA_LOADED,
            {
                "seasons": seasons,
                "source": source or DEFAULT_LOAD_SOURCE,
                "games_written": sum(
                    counts.games_loaded + counts.games_updated for counts in report.seasons.values()
                ),
            },
        )
    except Exception as exc:  # noqa: BLE001
        reason = f"{type(exc).__name__}: {redact(str(exc), database_url)}"
        logger.error("SportsDataLoaded was not published", extra={"reason": reason})
        failed = 1
    metrics.add_metric(name="SportsDataLoadedPublishFailed", unit=MetricUnit.Count, value=failed)
    metrics.flush_metrics()
    return result

"""PredictionsBatch Lambda entry point for the predictions SQS queue."""

from __future__ import annotations

import json
import logging
import time
from datetime import UTC, datetime
from typing import Any

from app.dependencies import get_event_bus, get_settings, open_session
from app.eventbus import PostEventBus
from app.migrate import redact
from app.predictions import live, settlement
from app.predictions.settlement import Session
from app.ratings import params as ratings_params
from app.ratings import service as ratings_service

DAILY_RUN = "PredictionsDailyRun"
ACCEPTED_DETAIL_TYPES = frozenset({"SportsDataLoaded", DAILY_RUN})
_PUBLISH_FAILED = "PicksSettledPublishFailed"

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def _event_bus() -> PostEventBus:
    return get_event_bus()


def run_model_step(session: Session) -> None:
    """The forecast step (PREDICTIONS-009), after settlement committed and
    published: app.predictions.live.refresh_forecasts in its own transaction,
    still under the run's session-level PREDICTIONS_LOCK_KEY. Commits, then
    logs each live model's report as one line starting with its key. On an
    error the caller rolls this transaction back; settlement stays committed.
    """
    started = time.perf_counter()
    reports = live.refresh_forecasts(session, now=datetime.now(UTC))
    session.commit()
    elapsed = time.perf_counter() - started
    for report in reports:
        logger.info("%s", report.line())
    logger.info("forecast step took %.1fs", elapsed)


def run_ratings_step(session: Session) -> None:
    """The Fanwire Rating's refresh (RATINGS-003), after the forecast step
    committed: app.ratings.service.refresh_ratings in its own transaction,
    still under the run's lock. An error rolls back only this transaction
    (settlement and the forecasts stay committed) and fails the run like a
    forecast error. Skipped, logged and not an error, while the constants are
    not the human-approved fit, so an unfitted deploy cannot loop a record."""
    if not ratings_params.FITTED:
        logger.info("fanwire-rating: skipped, the constants are not fitted")
        return
    started = time.perf_counter()
    report = ratings_service.refresh_ratings(session)
    session.commit()
    logger.info("%s", report.line())
    logger.info("ratings step took %.1fs", time.perf_counter() - started)


def _is_trigger(record: dict[str, Any]) -> bool:
    try:
        return json.loads(record["body"])["detail-type"] in ACCEPTED_DETAIL_TYPES
    except (KeyError, TypeError, ValueError):
        return False


def _publish(result: settlement.SettlementResult) -> None:
    failures = len(result.users)
    if failures:
        try:
            bus = _event_bus()
        except Exception as exc:  # noqa: BLE001 -- all publishes failed after commit
            logger.error("PicksSettled was not published: %s", type(exc).__name__)
        else:
            failures -= settlement.publish(result, bus)

    # CloudWatch Embedded Metric Format on stdout, including zero on clean runs.
    print(
        json.dumps(
            {
                "_aws": {
                    "Timestamp": time.time_ns() // 1_000_000,
                    "CloudWatchMetrics": [
                        {
                            "Namespace": "Fanwire/Predictions",
                            "Dimensions": [[]],
                            "Metrics": [{"Name": _PUBLISH_FAILED, "Unit": "Count"}],
                        }
                    ],
                },
                _PUBLISH_FAILED: failures,
            }
        )
    )


def _run() -> bool:
    try:
        session = open_session()
        try:
            with settlement.locked(session):
                try:
                    result = settlement.run(session)
                    session.commit()
                    _publish(result)
                    run_model_step(session)
                    run_ratings_step(session)
                except Exception:
                    session.rollback()
                    raise
        finally:
            session.close()
    except settlement.SettlementLocked:
        logger.warning("a predictions run is already running")
        return False
    except Exception as exc:  # noqa: BLE001 -- return the shared run failure to SQS
        try:
            database_url = get_settings().database_url
        except Exception:  # noqa: BLE001 -- settings may be the failure, so omit the reason
            logger.error("predictions run failed: %s", type(exc).__name__)
        else:
            reason = redact(str(exc).partition("\n")[0], database_url)
            logger.error("predictions run failed: %s: %s", type(exc).__name__, reason)
        return False

    logger.info(
        "settled %d picks, %d voided", result.picks_won + result.picks_lost, result.picks_voided
    )
    return True


def handler(event: dict[str, Any], context: Any) -> dict[str, list[dict[str, str]]]:
    records = event["Records"]
    failed = [record for record in records if not _is_trigger(record)]
    if len(failed) < len(records) and not _run():
        failed = records
    return {"batchItemFailures": [{"itemIdentifier": record["messageId"]} for record in failed]}

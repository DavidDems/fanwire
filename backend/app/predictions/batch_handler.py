"""PredictionsBatch Lambda entry point for the predictions SQS queue."""

from __future__ import annotations

import json
import logging
import time
from typing import Any

from app.dependencies import get_event_bus, get_settings, open_session
from app.eventbus import PostEventBus
from app.migrate import redact
from app.predictions import settlement
from app.predictions.settlement import Session

DAILY_RUN = "PredictionsDailyRun"
ACCEPTED_DETAIL_TYPES = frozenset({"SportsDataLoaded", DAILY_RUN})
_PUBLISH_FAILED = "PicksSettledPublishFailed"

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def _event_bus() -> PostEventBus:
    return get_event_bus()


def run_model_step(session: Session) -> None:
    """PREDICTIONS-009 fills this hook with the PredictionModel replay and forecasts."""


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

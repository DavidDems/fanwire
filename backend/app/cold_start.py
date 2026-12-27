"""The Api Lambda's per-container setup, run while the module loads (INFRA-014).

The Api function's first request after a cold start paid a p50 of 1,618 ms
building everything lazily inside the handler: the settings (and so the
database secret), the engine's first connection, Cognito's JWKS and the
boto3 clients. Lambda's init phase runs before the first request, so
app.main calls warm_up_if_lambda() at module level and the request path
then finds each piece already built in its own cached accessor. The S3 and
Cognito clients are the exception: the two routes that use them build them.

It is a warm-up, not a requirement: each step runs in its own try/except, a
failure is logged (step name and exception type only, never the message,
which can carry a connect string or the database password) and that piece
is left to the lazy path, as before. warm_up() never raises.

The database connection and Cognito's JWKS are both mostly waiting, so they
run at the same time. One "cold start" log line reports each step's time.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from threading import Thread

from aws_lambda_powertools import Logger

# _get_session_factory is private to app.dependencies; this module is the
# same top-level cross-cutting wiring, and the warm-up must fill that exact
# cache for the request path to find it.
from app.dependencies import _get_session_factory, get_event_bus, get_settings
from app.users.dependencies import prefetch_jwks

logger = Logger()


def _warm_settings() -> None:
    get_settings()


def _warm_database() -> None:
    # Open one connection and give it back, so the pool holds a live one.
    session = _get_session_factory()()
    try:
        session.connection()
    finally:
        session.close()


def _warm_jwks() -> None:
    prefetch_jwks(get_settings())


def _warm_clients() -> None:
    # Not S3's or Cognito's: only POST /media/uploads and a sign-up check use those,
    # and building both took every cold start about 80 ms of processor time.
    get_event_bus()


def warm_up() -> None:
    """Builds the settings, one pooled database connection, the JWKS and the
    event bus's client through their cached accessors. Each later step asks for
    the settings itself, so a failed settings step doesn't stop them."""
    # The processor time so far is Python starting and the imports.
    times = {"load_cpu_ms": round(time.process_time() * 1000)}
    started = time.perf_counter()

    def run(step: str, warm: Callable[[], None]) -> None:
        step_started = time.perf_counter()
        try:
            warm()
        except Exception as exc:  # noqa: BLE001  # a warm-up step never stops init
            logger.warning(
                "cold start warm-up step failed",
                extra={"step": step, "exception_type": type(exc).__name__},
            )
        times[f"{step}_ms"] = _ms_since(step_started)

    # First and alone: every other step reads them, and they hold the database secret.
    run("settings", _warm_settings)
    database = Thread(target=run, args=("database", _warm_database))
    database.start()
    run("jwks", _warm_jwks)
    # On one thread only: boto3's default session is not safe to share while it builds a client.
    run("clients", _warm_clients)
    database.join()
    times["warm_up_ms"] = _ms_since(started)
    logger.info("cold start", extra=times)


def _ms_since(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)


def warm_up_if_lambda() -> None:
    """Warms up only on Lambda, where the runtime sets AWS_LAMBDA_FUNCTION_NAME."""
    if os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
        warm_up()

"""INFRA-014: a warm-up step that fails is logged and left to the lazy path.

Written before app/cold_start.py exists, per AGENTS.md's TDD workflow.

The warm-up is not a requirement: a database outage at init must not stop
the container from answering the 503 it answers today. So each step
(settings, database, jwks, clients) runs in its own try/except. A failing
step is logged through app.cold_start.logger with its step name and the
exception's type name, never the exception's message (it can carry a
connect string or a secret); warm_up() never raises; the later steps still
run; and the request path then builds the failed piece lazily, as today.

Each test makes one step raise RuntimeError("password=s3cr3t-fake"), using
tests/test_cold_start.py's counting fakes.
"""

from __future__ import annotations

import importlib
from collections import Counter

import pytest

import app.dependencies as app_dependencies
import app.media.dependencies as media_dependencies
import app.users.dependencies as users_dependencies
from tests.test_cold_start import ColdStartFakes

ALL_CLIENTS = Counter({"events": 1, "s3": 1, "cognito-idp": 1})


@pytest.fixture
def fakes(monkeypatch):
    harness = ColdStartFakes(monkeypatch)
    harness.set_env()
    ColdStartFakes.clear_caches()
    harness.install()
    yield harness
    ColdStartFakes.clear_caches()


@pytest.fixture
def cold_start(fakes):
    module = importlib.import_module("app.cold_start")
    fakes.install_logger(module)
    return module


def _assert_logged_once_without_secret(fakes: ColdStartFakes, step: str) -> None:
    failures = fakes.logger.failures()
    assert len(failures) == 1, f"expected one failure logged, got {fakes.logger.records!r}"
    level, args, kwargs = failures[0]
    record_text = repr((args, kwargs))
    assert step in record_text, f"the log names the step {step!r}: {record_text}"
    assert "RuntimeError" in record_text, f"the log names the exception type: {record_text}"
    # A traceback would quote the message, so no exc_info and no logger.exception.
    assert level != "exception"
    assert not kwargs.get("exc_info")
    assert ColdStartFakes.SECRET not in fakes.logger.all_text()


def test_a_failing_settings_step_is_logged_and_the_later_steps_still_run(fakes, cold_start):
    fakes.fail_settings_times = 1

    cold_start.warm_up()

    _assert_logged_once_without_secret(fakes, "settings")
    # The settings are rebuilt by the next step that asks for them, so each
    # later step still does its work.
    assert fakes.engines_made == 1
    assert fakes.checkouts == 1
    assert fakes.jwks_fetches == 1
    assert fakes.clients == ALL_CLIENTS


def test_a_failing_database_step_is_logged_and_the_later_steps_still_run(fakes, cold_start):
    fakes.fail_database = True

    cold_start.warm_up()

    _assert_logged_once_without_secret(fakes, "database")
    assert fakes.jwks_fetches == 1
    assert fakes.clients == ALL_CLIENTS

    # The request path then builds the engine lazily, as today.
    fakes.fail_database = False
    app_dependencies._get_session_factory()
    assert fakes.engines_made == 2


def test_a_failing_jwks_step_is_logged_and_the_later_steps_still_run(fakes, cold_start):
    fakes.fail_jwks = True

    cold_start.warm_up()

    _assert_logged_once_without_secret(fakes, "jwks")
    assert fakes.engines_made == 1
    assert fakes.clients == ALL_CLIENTS

    # The request path then fetches the JWKS lazily, as today.
    fakes.fail_jwks = False
    settings = app_dependencies.get_settings()
    users_dependencies.prefetch_jwks(settings)
    assert fakes.jwks_fetches == 2


def test_a_failing_clients_step_is_logged_and_the_request_path_builds_them_lazily(
    fakes, cold_start
):
    fakes.fail_clients = True

    cold_start.warm_up()

    _assert_logged_once_without_secret(fakes, "clients")
    # The earlier steps were not undone by the failure.
    assert fakes.settings_built == 1
    assert fakes.checkouts == 1
    assert fakes.jwks_fetches == 1

    # Nothing failed got cached: the request path builds each client lazily.
    fakes.fail_clients = False
    app_dependencies.get_event_bus()
    media_dependencies.get_s3_client()
    users_dependencies.get_cognito_client()
    assert fakes.clients == ALL_CLIENTS

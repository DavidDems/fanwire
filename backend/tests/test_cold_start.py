"""INFRA-014: the Api function's per-container setup runs while it loads.

Written before app/cold_start.py and app.users.dependencies.prefetch_jwks
exist, per AGENTS.md's TDD workflow.

The Api Lambda's first request after a cold start paid a p50 of 1,618 ms
building everything lazily: the settings (and so the database secret), the
engine's first connection, the Cognito JWKS and the boto3 clients. A warm-up
in app.cold_start, which app.main calls at module level, builds them through
the same cached accessors the request path uses, so a request finds them
built. It only runs on Lambda (AWS_LAMBDA_FUNCTION_NAME set), and only
app.main calls it: the other Lambda entry points never warm up.

Every fake here counts calls, so "built once" means once across warm_up()
plus two later uses of the request path's accessors. No test touches a real
database, AWS or the network; app.cold_start is imported inside each test so
that, before it exists, each test fails on its own rather than the file
failing to collect.

The fakes and cache handling live in `ColdStartFakes`, which
tests/test_cold_start_failures.py reuses.
"""

from __future__ import annotations

import ast
import importlib
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import boto3  # type: ignore[import-untyped]  # no boto3 stubs/py.typed marker installed
import pytest
from sqlalchemy import create_engine, event

import app.dependencies as app_dependencies
import app.media.dependencies as media_dependencies
import app.users.dependencies as users_dependencies
import app.users.jwks as users_jwks
from app.settings import Settings
from app.users.auth import InvalidTokenError

BACKEND_ROOT = Path(__file__).resolve().parent.parent

# A fake URL: make_engine is replaced below, so nothing ever connects to it.
FAKE_DATABASE_URL = "postgresql+psycopg://fanwire:s3cr3t-fake@db.invalid:5432/fanwire"
FAKE_USER_POOL_ID = "us-east-1_FAKEPOOL"
FAKE_BUS_NAME = "PostEventBus"

# Every Lambda entry point infra/lib/app-stack.ts names in a `command:` other
# than app.main.handler (the Api function, the only one that warms up).
OTHER_LAMBDA_MODULES = [
    "app.media.lambda_handler",
    "app.notifications.lambda_handler",
    "app.predictions.batch_handler",
    "app.account_deletion_handler",
    "app.migrate",
    "app.events.load_handler",
    "app.events.refresh_handler",
]

_FAILURE_LEVELS = ("warning", "error", "exception", "critical")


class RecordingLogger:
    """Stands in for app.cold_start.logger (a Powertools Logger): records
    every call's level, positional arguments and keyword arguments."""

    def __init__(self) -> None:
        self.records: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    def _record(self, level: str):
        def log(*args: Any, **kwargs: Any) -> None:
            self.records.append((level, args, kwargs))

        return log

    def __getattr__(self, name: str):
        if name in ("debug", "info", "warning", "error", "exception", "critical"):
            return self._record(name)
        raise AttributeError(name)

    def failures(self) -> list[tuple[str, tuple[Any, ...], dict[str, Any]]]:
        return [record for record in self.records if record[0] in _FAILURE_LEVELS]

    def all_text(self) -> str:
        # repr, not str: an exception passed as a value shows its message here.
        return "\n".join(repr(record) for record in self.records)


class ColdStartFakes:
    """Counting fakes for each warm-up step's work, installed with
    monkeypatch, and the caches they sit behind cleared before and after.

    - settings: app.dependencies.Settings wrapped to count constructions;
      the environment holds a plain DATABASE_URL, so no Secrets Manager call.
    - database: app.dependencies.make_engine returns an in-memory SQLite
      engine whose pool counts checkouts and checkins.
    - jwks: app.users.jwks._fetch_over_https replaced by a counting fake (a
      JWKSProvider captures the default fetcher when it is constructed). The
      provider is app.users.dependencies._jwks_provider(region,
      user_pool_id), cached, shared by _default_token_verifier and
      prefetch_jwks.
    - clients: boto3.client (one object shared by every module that does
      `import boto3`) replaced by a counting fake.

    Each `fail_*` flag makes that step's work raise
    RuntimeError("password=s3cr3t-fake") while it is set.
    """

    SECRET = "s3cr3t-fake"

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.monkeypatch = monkeypatch
        self.settings_built = 0
        self.engines_made = 0
        self.checkouts = 0
        self.checkins = 0
        self.jwks_fetches = 0
        self.clients: Counter[str] = Counter()
        self.fail_settings_times = 0
        self.fail_database = False
        self.fail_jwks = False
        self.fail_clients = False
        self.logger = RecordingLogger()

    # ----------------------------------------------------------------- setup

    def set_env(self, *, perf_jwks_path: str | None = None) -> None:
        mp = self.monkeypatch
        for name in (
            "DATABASE_SECRET_ARN",
            "DATABASE_HOST",
            "DATABASE_NAME",
            "ENVIRONMENT",
            "PERF_JWKS_PATH",
            "AWS_LAMBDA_FUNCTION_NAME",
            "ACCOUNT_LIFECYCLE_ENABLED",
        ):
            mp.delenv(name, raising=False)
        mp.setenv("DATABASE_URL", FAKE_DATABASE_URL)
        mp.setenv("AWS_DEFAULT_REGION", "us-east-1")
        mp.setenv("COGNITO_REGION", "us-east-1")
        mp.setenv("COGNITO_USER_POOL_ID", FAKE_USER_POOL_ID)
        mp.setenv("COGNITO_APP_CLIENT_ID", "fake-app-client")
        mp.setenv("POST_EVENT_BUS_NAME", FAKE_BUS_NAME)
        if perf_jwks_path is not None:
            mp.setenv("ENVIRONMENT", "perf")
            mp.setenv("PERF_JWKS_PATH", perf_jwks_path)

    def install(self) -> None:
        mp = self.monkeypatch
        real_settings = Settings

        def counting_settings(*args: Any, **kwargs: Any) -> Settings:
            self.settings_built += 1
            if self.fail_settings_times > 0:
                self.fail_settings_times -= 1
                raise RuntimeError(f"password={self.SECRET}")
            return real_settings(*args, **kwargs)

        def counting_make_engine(database_url: str):
            self.engines_made += 1
            if self.fail_database:
                raise RuntimeError(f"password={self.SECRET}")
            engine = create_engine("sqlite://")

            @event.listens_for(engine, "checkout")
            def _on_checkout(*_: Any) -> None:
                self.checkouts += 1

            @event.listens_for(engine, "checkin")
            def _on_checkin(*_: Any) -> None:
                self.checkins += 1

            return engine

        def counting_fetch(url: str) -> dict[str, Any]:
            self.jwks_fetches += 1
            if self.fail_jwks:
                raise RuntimeError(f"password={self.SECRET}")
            return {"keys": []}

        def counting_boto3_client(service_name: str, *args: Any, **kwargs: Any) -> object:
            if self.fail_clients:
                raise RuntimeError(f"password={self.SECRET}")
            self.clients[service_name] += 1
            return object()

        mp.setattr(app_dependencies, "Settings", counting_settings)
        mp.setattr(app_dependencies, "make_engine", counting_make_engine)
        mp.setattr(users_jwks, "_fetch_over_https", counting_fetch)
        mp.setattr(boto3, "client", counting_boto3_client)

    def install_logger(self, cold_start_module: Any) -> None:
        self.monkeypatch.setattr(cold_start_module, "logger", self.logger)

    @staticmethod
    def clear_caches() -> None:
        app_dependencies.get_settings.cache_clear()
        app_dependencies._get_session_factory.cache_clear()
        app_dependencies._events_client.cache_clear()
        app_dependencies.get_event_bus.cache_clear()
        media_dependencies.get_s3_client.cache_clear()
        users_dependencies.get_cognito_client.cache_clear()
        users_dependencies._default_token_verifier.cache_clear()
        # The one JWKSProvider per Cognito pool that both the verifier and
        # prefetch_jwks use: a provider left from another test would keep
        # that test's fetcher and its cached JWKS.
        users_dependencies._jwks_provider.cache_clear()
        users_dependencies._perf_token_verifier.cache_clear()

    # ------------------------------------------------------- the request path

    def use_request_path(self) -> None:
        """What requests do with each piece: the accessors, called again."""
        settings = app_dependencies.get_settings()
        app_dependencies._get_session_factory()
        app_dependencies.get_event_bus()
        media_dependencies.get_s3_client()
        users_dependencies.get_cognito_client()
        users_dependencies.get_token_verifier(settings)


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


# ------------------------------------------------------------ only on Lambda


def test_warm_up_if_lambda_warms_up_once_on_lambda(monkeypatch):
    cold_start = importlib.import_module("app.cold_start")
    calls = []
    monkeypatch.setattr(cold_start, "warm_up", calls.append)
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "fanwire-Api")
    handler = object()

    cold_start.warm_up_if_lambda(handler)

    assert calls == [handler]


@pytest.mark.parametrize("function_name", [None, ""])
def test_warm_up_if_lambda_does_nothing_off_lambda(monkeypatch, function_name):
    cold_start = importlib.import_module("app.cold_start")
    calls = []
    monkeypatch.setattr(cold_start, "warm_up", calls.append)
    if function_name is None:
        monkeypatch.delenv("AWS_LAMBDA_FUNCTION_NAME", raising=False)
    else:
        monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", function_name)

    cold_start.warm_up_if_lambda(object())

    assert calls == []


def _is_warm_up_if_lambda_call(node: ast.stmt) -> bool:
    if not isinstance(node, ast.Expr) or not isinstance(node.value, ast.Call):
        return False
    func = node.value.func
    if isinstance(func, ast.Name):
        return func.id == "warm_up_if_lambda"
    if isinstance(func, ast.Attribute):
        return func.attr == "warm_up_if_lambda"
    return False


def test_app_main_calls_warm_up_if_lambda_at_module_level_after_the_handler():
    # Parsed, not re-imported: other tests hold references to app.main.app.
    tree = ast.parse((BACKEND_ROOT / "app" / "main.py").read_text(encoding="utf-8"))
    body = tree.body

    calls = [index for index, node in enumerate(body) if _is_warm_up_if_lambda_call(node)]
    handler = [
        index
        for index, node in enumerate(body)
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "handler" for target in node.targets)
    ]

    assert len(calls) == 1, "app.main must call warm_up_if_lambda() once at module level"
    assert handler and calls[0] > handler[0], "the warm-up runs after `handler = Mangum(app)`"
    assert ast.unparse(body[calls[0]]) == "warm_up_if_lambda(handler)"


# ---------------------------------------------------------------- happy path


def test_warm_up_builds_the_settings_once(fakes, cold_start):
    cold_start.warm_up()
    assert fakes.settings_built == 1

    first = app_dependencies.get_settings()
    second = app_dependencies.get_settings()

    assert fakes.settings_built == 1
    assert first is second


def test_warm_up_opens_one_pooled_connection_and_returns_it(fakes, cold_start):
    cold_start.warm_up()

    assert fakes.engines_made == 1
    assert fakes.checkouts == 1
    assert fakes.checkins == 1, "the warm-up's connection goes back to the pool"

    factory = app_dependencies._get_session_factory()
    assert app_dependencies._get_session_factory() is factory
    assert fakes.engines_made == 1


def test_warm_up_fetches_the_jwks_through_the_verifiers_own_provider(fakes, cold_start):
    cold_start.warm_up()
    assert fakes.jwks_fetches == 1

    settings = app_dependencies.get_settings()
    verifier = users_dependencies.get_token_verifier(settings)
    with pytest.raises(InvalidTokenError):
        verifier.verify("not-a-jwt")
    users_dependencies.prefetch_jwks(settings)

    assert fakes.jwks_fetches == 1, "a later verify finds the JWKS the warm-up cached"


def test_prefetch_jwks_fills_the_cache_the_token_verifier_reads(fakes):
    settings = app_dependencies.get_settings()

    users_dependencies.prefetch_jwks(settings)
    assert fakes.jwks_fetches == 1

    verifier = users_dependencies.get_token_verifier(settings)
    with pytest.raises(InvalidTokenError):
        verifier.verify("not-a-jwt")

    assert fakes.jwks_fetches == 1


def test_warm_up_builds_only_the_event_bus_client(fakes, cold_start):
    """Uploads, sign-up and account deletion build the S3 and Cognito clients when they need
    them: every cold start paid for both, and no page load uses either."""
    cold_start.warm_up()
    assert fakes.clients == Counter({"events": 1})

    first = (
        app_dependencies.get_event_bus(),
        media_dependencies.get_s3_client(),
        users_dependencies.get_cognito_client(),
    )
    second = (
        app_dependencies.get_event_bus(),
        media_dependencies.get_s3_client(),
        users_dependencies.get_cognito_client(),
    )

    assert fakes.clients == Counter({"events": 1, "s3": 1, "cognito-idp": 1})
    assert all(a is b for a, b in zip(first, second, strict=True))


def test_warm_up_then_two_requests_do_each_piece_of_work_once(fakes, cold_start):
    cold_start.warm_up()
    fakes.use_request_path()
    fakes.use_request_path()

    assert fakes.settings_built == 1
    assert fakes.engines_made == 1
    assert fakes.checkouts == 1
    assert fakes.jwks_fetches == 1
    # The two the warm-up leaves out are built by the first use and kept.
    assert fakes.clients == Counter({"events": 1, "s3": 1, "cognito-idp": 1})
    assert fakes.logger.failures() == []


def test_warm_up_with_a_perf_jwks_file_makes_no_network_fetch(fakes, monkeypatch, tmp_path):
    jwks_file = tmp_path / "perf-jwks.json"
    jwks_file.write_text(json.dumps({"keys": []}), encoding="utf-8")
    fakes.set_env(perf_jwks_path=str(jwks_file))
    cold_start = importlib.import_module("app.cold_start")
    fakes.install_logger(cold_start)

    cold_start.warm_up()

    assert fakes.jwks_fetches == 0
    assert fakes.logger.failures() == []


# ---------------------------------------------- the other Lambda entry points


@pytest.mark.parametrize("module_name", OTHER_LAMBDA_MODULES)
def test_other_lambda_entry_points_do_not_import_app_main_or_warm_up(module_name):
    module_path = BACKEND_ROOT / Path(*module_name.split("."))
    assert module_path.with_suffix(".py").is_file(), f"{module_name} has moved; update this list"

    env = dict(os.environ)
    env["AWS_LAMBDA_FUNCTION_NAME"] = "fanwire-Other"
    env.setdefault("DATABASE_URL", FAKE_DATABASE_URL)
    script = (
        "import importlib, json, sys\n"
        f"importlib.import_module({module_name!r})\n"
        "print(json.dumps({'main': 'app.main' in sys.modules,"
        " 'cold_start': 'app.cold_start' in sys.modules}))\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=BACKEND_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )

    assert proc.returncode == 0, proc.stderr
    loaded = json.loads(proc.stdout.strip().splitlines()[-1])
    assert loaded == {"main": False, "cold_start": False}

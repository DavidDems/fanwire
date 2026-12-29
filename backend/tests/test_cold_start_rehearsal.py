"""The warm-up does the framework's one-time work, so the first visitor does not wait for it.

Lambda gives a 512 MB function 0.29 of a processor inside a request and more while it loads.
SQLAlchemy configuring its models and FastAPI's first dispatch ran in the first request.
"""

import logging
import threading

from fastapi import FastAPI
from mangum import Mangum

from app import main
from tests.test_cold_start import ColdStartFakes, cold_start, fakes  # noqa: F401 -- fixtures


class RecordingHandler:
    """Stands in for app.main.handler: keeps each event and answers `status`."""

    def __init__(self, status=200):
        self.events = []
        self.status = status

    def __call__(self, event, context):
        self.events.append(event)
        return {"statusCode": self.status, "body": ColdStartFakes.SECRET}


def test_it_configures_the_models_and_reads_health_with_no_caller(cold_start, monkeypatch):  # noqa: F811
    handler = RecordingHandler()
    reads_before = []
    monkeypatch.setattr(
        cold_start, "configure_mappers", lambda: reads_before.append(len(handler.events))
    )
    cold_start.warm_up(handler)
    assert reads_before == [0]
    (event,) = handler.events
    assert (event["requestContext"]["http"]["method"], event["rawPath"]) == ("GET", "/health")
    assert event["headers"] == {}, "no token: a warm-up never acts as a user"


def test_it_runs_while_the_settings_are_still_awaited(cold_start, monkeypatch):  # noqa: F811
    health_read = threading.Event()
    in_time = []
    monkeypatch.setattr(
        cold_start, "_warm_settings", lambda: in_time.append(health_read.wait(timeout=5))
    )

    def handler(event, context):
        health_read.set()
        return {"statusCode": 200}

    cold_start.warm_up(handler)
    assert in_time == [True]


def test_the_real_app_answers_it_without_settings_or_a_database(fakes, cold_start, monkeypatch):  # noqa: F811
    for step in ("settings", "database", "jwks", "clients"):
        monkeypatch.setattr(cold_start, f"_warm_{step}", lambda: None)
    answers = []

    def handler(event, context):
        answers.append(main.handler(event, context))
        return answers[-1]

    cold_start.warm_up(handler)
    assert [answer["statusCode"] for answer in answers] == [200]
    assert fakes.logger.failures() == []
    assert (fakes.settings_built, fakes.engines_made) == (0, 0)


def test_a_failing_read_is_logged_by_step_and_type_only(fakes, cold_start):  # noqa: F811
    cold_start.warm_up(RecordingHandler(status=503))
    (failure,) = fakes.logger.failures()
    assert failure[2]["extra"] == {"step": "framework", "exception_type": "RehearsalError"}
    assert ColdStartFakes.SECRET not in fakes.logger.all_text()
    assert fakes.checkins == 1, "the other steps still ran"


def test_an_exception_in_the_app_leaves_no_message_in_the_logs(fakes, cold_start, caplog):  # noqa: F811
    """Mangum logs the whole traceback of an exception the app does not handle."""
    broken = FastAPI()

    @broken.get("/health")
    def health():
        raise RuntimeError(f"password={ColdStartFakes.SECRET}")

    real, events = Mangum(broken, lifespan="off"), []

    def handler(event, context):
        events.append(event)
        return real(event, context)

    with caplog.at_level(logging.DEBUG):
        cold_start.warm_up(handler)
        assert len(events) == 1
        assert ColdStartFakes.SECRET not in caplog.text + fakes.logger.all_text()
        # Only during the warm-up: a visitor's failing request is logged as before.
        real(events[0], None)
    assert ColdStartFakes.SECRET in caplog.text


def test_the_log_line_reports_its_time(fakes, cold_start):  # noqa: F811
    cold_start.warm_up(RecordingHandler())
    (extra,) = [k["extra"] for _, a, k in fakes.logger.records if a == ("cold start",)]
    assert "framework_ms" in extra

"""The app runs none of FastAPI's native OpenTelemetry instrumentation.

FastAPI (0.160+) instruments every request when it believes a global
OpenTelemetry provider is configured. Fanwire configures none, and
opentelemetry-api 1.46.0 broke FastAPI's check for that: its default logs
provider moved module, so FastAPI took it for a configured one, switched
telemetry on and then called `get_logger` with a signature 1.46.0 no longer
accepts, failing every request with a 500. The app turns each signal off
itself, so a request never consults a provider whatever the installed
versions are.

Each case stands in a global provider that looks configured (a Mock is no
deferred proxy) and checks the request succeeds without asking for it.
"""

from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from opentelemetry import _logs, metrics, trace

from app.main import app


@pytest.mark.parametrize(
    ("module", "getter"),
    [
        (trace, "get_tracer_provider"),
        (metrics, "get_meter_provider"),
        (_logs, "get_logger_provider"),
    ],
    ids=["tracing", "metrics", "logs"],
)
def test_a_request_consults_no_telemetry_provider(
    monkeypatch: pytest.MonkeyPatch, module: object, getter: str
) -> None:
    get_provider = Mock(name=getter, return_value=Mock(name="provider"))
    monkeypatch.setattr(module, getter, get_provider)

    response = TestClient(app, raise_server_exceptions=False).get("/health")

    assert response.status_code == 200
    get_provider.assert_not_called()

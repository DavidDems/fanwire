"""One log line per API request on Lambda: route template, status, time (ADR 0062).

The gateway sends every address through one catch-all route, so only the app
can name the route. The line holds no address, query, header or user.
"""

import json
import logging
from typing import Any

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from mangum import Mangum

from app import request_log
from app.main import app as real_app
from app.request_log import RequestLog


@pytest.fixture
def lines(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, dict[str, Any]]]:
    written: list[tuple[str, dict[str, Any]]] = []
    monkeypatch.setattr(
        request_log.logger, "info", lambda message, extra: written.append((message, extra))
    )
    return written


def _app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(RequestLog)

    @app.get("/players/{player_id}")
    def player(player_id: int) -> dict[str, int]:
        if player_id == 404:
            raise HTTPException(status_code=404)
        if player_id == 500:
            raise RuntimeError("private words")
        return {"id": player_id}

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


def _event(path: str, query: str = "", request_id: str | None = "gateway-id") -> dict[str, Any]:
    http = {"method": "GET", "path": path, "protocol": "HTTP/1.1", "sourceIp": "192.0.2.7"}
    context: dict[str, Any] = {"http": http, "stage": "$default"}
    if request_id is not None:
        context["requestId"] = request_id
    return {
        "version": "2.0",
        "rawPath": path,
        "rawQueryString": query,
        "headers": {"authorization": "Bearer secret-token"},
        "requestContext": context,
        "isBase64Encoded": False,
    }


@pytest.mark.parametrize(
    ("path", "route", "status"),
    [
        ("/players/7", "/players/{player_id}", 200),
        ("/players/404", "/players/{player_id}", 404),
        ("/players/500", "/players/{player_id}", 500),
        ("/players/not-a-number", "/players/{player_id}", 422),
        ("/wp-admin", "unmatched", 404),
    ],
)
def test_a_request_is_one_line_with_its_route_template(
    lines: list[tuple[str, dict[str, Any]]], path: str, route: str, status: int
) -> None:
    logging.getLogger("mangum.http").disabled = True
    try:
        response = Mangum(_app(), lifespan="off")(_event(path, "q=private"), None)
    finally:
        logging.getLogger("mangum.http").disabled = False

    assert response["statusCode"] == status
    [(message, fields)] = lines
    assert message == "request"
    app_ms = fields.pop("app_ms")
    assert isinstance(app_ms, int) and 0 <= app_ms < 5000
    assert fields == {
        "request_id": "gateway-id",
        "method": "GET",
        "route": route,
        "status": status,
    }
    for private in ("private", "192.0.2.7", "secret-token", "not-a-number", "wp-admin"):
        assert private not in json.dumps(lines)


def test_the_health_check_is_not_logged(lines: list[tuple[str, dict[str, Any]]]) -> None:
    """The keep-warm call asks it every five minutes and no visitor does."""
    Mangum(_app(), lifespan="off")(_event("/health", request_id=None), None)

    assert lines == []


def test_nothing_is_logged_outside_lambda(lines: list[tuple[str, dict[str, Any]]]) -> None:
    TestClient(_app()).get("/players/7")

    assert lines == []


def test_the_real_app_logs_its_requests(lines: list[tuple[str, dict[str, Any]]]) -> None:
    Mangum(real_app, lifespan="off")(_event("/players/7/nowhere"), None)

    assert [fields["route"] for _, fields in lines] == ["unmatched"]

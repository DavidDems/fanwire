"""The results tests' no-network rule (EVENTS-019).

Every test under tests/results/ runs with `socket.socket` and
`urllib.request.urlopen` replaced by functions that fail the test, so a
client that reaches for the real network fails instead of calling
balldontlie. A test that asks for the suite's `postgres_url` (the loader
round trip in test_results_load.py) is exempt: it needs its Postgres socket.
"""

from __future__ import annotations

import socket
import urllib.request

import pytest


@pytest.fixture(autouse=True)
def _no_network(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    if "postgres_url" in request.fixturenames:
        return

    def _refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("a results test opened a network connection")

    monkeypatch.setattr(socket, "socket", _refuse)
    monkeypatch.setattr(urllib.request, "urlopen", _refuse)

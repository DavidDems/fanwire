"""The interactive API docs and the schema document exist only on the dev server.

Production visitors have no use for them, and building the document took 1.6 s
of a container on its first request. Only `ENVIRONMENT=development`, which
Settings refuses on a deployed function, switches them on.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PATHS = ["/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"]
STATUSES = f"""
from fastapi.testclient import TestClient
from app.main import app
client = TestClient(app)
print([client.get(path).status_code for path in {PATHS}])
"""


def _statuses(environment: str | None) -> str:
    # A process of its own: app.main reads the variable once, when it is imported.
    env = {name: value for name, value in os.environ.items() if name != "ENVIRONMENT"}
    if environment is not None:
        env["ENVIRONMENT"] = environment
    result = subprocess.run(
        [sys.executable, "-c", STATUSES],
        cwd=BACKEND_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


@pytest.mark.parametrize("environment", [None, "production"])
def test_there_are_no_api_docs_outside_the_dev_server(environment: str | None) -> None:
    assert _statuses(environment) == "[404, 404, 404, 404]"


def test_the_dev_server_has_them() -> None:
    assert _statuses("development") == "[200, 200, 200, 200]"

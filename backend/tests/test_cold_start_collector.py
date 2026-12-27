"""Importing the Api on Lambda runs no garbage collection, and leaves none for the first request.

Loading creates hundreds of thousands of objects that live as long as the container. Python's
collector walked them again and again while they were being made. Pausing it alone would only
move that walk into the first request, where Lambda gives far less processor time, so the
loaded objects are also frozen: no later collection walks them.
"""

import gc
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from app.startup_gc import collector_paused

BACKEND_ROOT = Path(__file__).resolve().parent.parent

LOAD = """
import gc, json, sys
started = 0
def count(phase, info):
    global started
    # While app.main imports: FastAPI comes first, and `app` exists once they are done.
    importing = "fastapi" in sys.modules and not hasattr(sys.modules.get("app.main"), "app")
    started += phase == "start" and importing
gc.callbacks.append(count)
import app.main
print(json.dumps({"collections": started, "enabled": gc.isenabled(), "frozen": gc.get_freeze_count()}))
"""


def _load_main(**extra: str) -> dict[str, int]:
    # Nothing listens on the port and the key file is never read: the warm-up logs the
    # database's failure and goes on, and no step reaches the network.
    env = {
        **os.environ,
        "DATABASE_URL": "postgresql+psycopg://fanwire:fake@127.0.0.1:1/fanwire",
        "ENVIRONMENT": "perf",
        "PERF_JWKS_PATH": "unused.json",
        "AWS_DEFAULT_REGION": "us-east-1",
        **extra,
    }
    if "AWS_LAMBDA_FUNCTION_NAME" not in extra:
        env.pop("AWS_LAMBDA_FUNCTION_NAME", None)
    done = subprocess.run(
        [sys.executable, "-c", LOAD],
        cwd=BACKEND_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.splitlines()[-1])


def test_importing_on_lambda_collects_nothing_and_freezes_what_it_loaded():
    loaded = _load_main(AWS_LAMBDA_FUNCTION_NAME="fanwire-Api")
    assert loaded["collections"] == 0
    assert loaded["enabled"], "requests are collected as usual"
    assert loaded["frozen"] > 0


def test_importing_anywhere_else_leaves_the_collector_alone():
    loaded = _load_main()
    assert loaded["collections"] > 0
    assert loaded["enabled"]
    assert loaded["frozen"] == 0


def test_a_failed_import_switches_the_collector_on_again(monkeypatch):
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "fanwire-Api")
    frozen = gc.get_freeze_count()
    with pytest.raises(ImportError), collector_paused():
        assert not gc.isenabled()
        raise ImportError("a module that does not load")
    assert gc.isenabled()
    assert gc.get_freeze_count() == frozen, "a failed load is not kept alive"

"""perf/cold_start.py judges the deployed image, and perf/live_probe.py times the live site."""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from time import sleep

import pytest

from perf import cold_start, live_probe, publish

SAMPLE = {"import_ms": 1000, "modules": 1074, "uncompiled": 0}


def samples(*times, **changes):
    return [SAMPLE | {"import_ms": t} | changes for t in times]


def test_the_typical_start_is_the_median():
    result = cold_start.summarize(samples(900, 5000, 1000))
    assert result == {"import_ms": 1000, "modules": 1074, "uncompiled": 0, "samples": 3}


def test_an_image_within_its_limits_passes():
    assert cold_start.problems(cold_start.summarize(samples(1)), max_modules=1100) == []


def test_code_that_every_start_would_compile_again_fails():
    found = cold_start.problems(cold_start.summarize(samples(1, uncompiled=122)), max_modules=1100)
    assert len(found) == 1 and "122" in found[0]


def test_loading_more_modules_than_allowed_fails_and_time_never_does():
    slow = cold_start.summarize(samples(60_000, modules=1101))
    found = cold_start.problems(slow, max_modules=1100)
    assert len(found) == 1 and "1101" in found[0]


def test_the_lambda_image_is_built_with_the_app_compiled():
    dockerfile = (Path(__file__).resolve().parents[2] / "docker/backend.Dockerfile").read_text(
        encoding="utf-8"
    )
    assert "compileall" in dockerfile.split("\nFROM base AS lambda\n", 1)[1]


@pytest.fixture
def site():
    """A site whose first answer is slow, as after a cold start."""
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            if len(seen) == 1:
                sleep(0.4)
            self.send_response(503 if self.path == "/down" else 200)
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", seen
    server.shutdown()


def test_the_probe_compares_the_first_call_with_the_next_ones(site):
    url, seen = site
    result = live_probe.probe(f"{url}/health", calls=3)
    assert len(seen) == 3  # never more than asked: this is the live site
    assert result["first_ms"] >= 400 > result["next_ms"]
    assert set(result) == {"at", "first_ms", "next_ms"}


def test_a_failed_call_is_not_recorded_as_a_time(site):
    with pytest.raises(live_probe.ProbeError):
        live_probe.probe(f"{site[0]}/down", calls=3)


def test_each_probe_adds_one_row_and_the_newest_are_shown(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    for day in (1, 2):
        source = tmp_path / "probe.json"
        row = {"at": f"2026-12-0{day}T09:00:00Z", "first_ms": 3000 + day, "next_ms": 60}
        source.write_text(json.dumps(row), encoding="utf-8")
        publish.publish_live(source, data)
    assert len((data / "live" / "cold-start.jsonl").read_text(encoding="utf-8").splitlines()) == 2
    index = (data / "README.md").read_text(encoding="utf-8")
    assert index.index("3002") < index.index("3001")


@pytest.mark.parametrize("bad", [{"first_ms": "x"}, {"at": "today"}, {"extra": 1}])
def test_a_probe_row_with_anything_else_in_it_is_refused(tmp_path, bad):
    source = tmp_path / "probe.json"
    row = {"at": "2026-12-01T09:00:00Z", "first_ms": 3000, "next_ms": 60} | bad
    source.write_text(json.dumps(row), encoding="utf-8")
    with pytest.raises(publish.PublishError):
        publish.publish_live(source, tmp_path)
    assert not (tmp_path / "live").exists()

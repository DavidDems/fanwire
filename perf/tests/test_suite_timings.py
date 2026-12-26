"""The test suites time themselves, and perf.suite_report ranks where the time went (ADR 0061)."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from perf import publish, suite_report

ROOT = Path(__file__).resolve().parents[2]
COMMIT = "c0ffee1234567890c0ffee1234567890c0ffee12"
TESTS = """
import time, pytest

@pytest.fixture(scope="module")
def database():
    time.sleep(0.2)
    yield

@pytest.mark.parametrize("n", [1, 2])
def test_reads(database, n):
    time.sleep(0.05)

def test_fails():
    assert False
"""


# What freezegun does: it swaps the clock in every loaded module, pytest's own included.
FROZEN = """
import sys, time, pytest

@pytest.fixture
def frozen():
    real, fake = time.perf_counter, lambda: -1e9
    places = [
        (module, name)
        for module in list(sys.modules.values())
        for name, value in list(getattr(module, "__dict__", {}).items())
        if value is real
    ]
    for module, name in places:
        setattr(module, name, fake)
    yield
    for module, name in places:
        setattr(module, name, real)

def test_with_a_frozen_clock(frozen):
    time.sleep(0.05)
"""


def run_pytest(tmp_path, out, tests=TESTS):
    (tmp_path / "test_sample.py").write_text(tests, encoding="utf-8")
    environment = os.environ | {
        "PYTHONPATH": str(ROOT / "perf" / "suites"),
        "PYTEST_ADDOPTS": "-p pytest_timings",
        "SUITE_TIMES": str(out),
    }
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_sample.py"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )


def test_pytest_writes_each_files_phases(tmp_path):
    out = tmp_path / "out" / "backend.json"
    assert run_pytest(tmp_path, out).returncode == 1  # the suite's own verdict, unchanged
    timings = json.loads(out.read_text(encoding="utf-8"))
    assert (timings["schema"], timings["suite"], timings["passed"]) == (1, "backend", False)
    (file,) = timings["files"]
    assert (file["file"], file["tests"]) == ("test_sample.py", 3)
    assert file["phases"]["setup"] >= 0.2  # the module's fixture, not a test's own time
    assert 0.1 <= file["phases"]["call"] < 0.2
    assert timings["wall_s"] >= 0.3
    assert {test["id"] for test in timings["tests"]} == {
        "test_sample.py::test_reads[1]",
        "test_sample.py::test_reads[2]",
        "test_sample.py::test_fails",
    }


def test_a_test_that_freezes_the_clock_is_still_timed(tmp_path):
    out = tmp_path / "backend.json"
    assert run_pytest(tmp_path, out, FROZEN).returncode == 0
    (file,) = json.loads(out.read_text(encoding="utf-8"))["files"]
    assert all(0 <= seconds < 5 for seconds in file["phases"].values())
    assert file["phases"]["call"] >= 0.05


def test_a_timing_file_that_cannot_be_written_never_changes_the_verdict(tmp_path):
    (tmp_path / "blocked").write_text("a file, not a directory", encoding="utf-8")
    result = run_pytest(tmp_path, tmp_path / "blocked" / "backend.json")
    assert result.returncode == 1
    assert "1 failed, 2 passed" in result.stdout
    assert "no suite timings" in result.stdout + result.stderr


def timings(suite="backend", wall=100.0, files=None, passed=True):
    files = files or [("a.py", 2, {"setup": 60.0, "call": 10.0}), ("b.py", 5, {"call": 30.0})]
    return {
        "schema": 1,
        "suite": suite,
        "passed": passed,
        "started_at": "2026-12-26T10:11:12Z",
        "wall_s": wall,
        "files": [{"file": f, "tests": n, "phases": p} for f, n, p in files],
        "tests": [{"id": f"{f}::t", "file": f, "seconds": sum(p.values())} for f, _, p in files],
    }


def write(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def make_report(tmp_path, *suites, extra=(), out="report"):
    paths = [write(tmp_path / f"{i}.json", suite) for i, suite in enumerate(suites)]
    arguments = [*map(str, paths), "--out", str(tmp_path / out), "--commit", COMMIT, *extra]
    return suite_report.main(arguments), tmp_path / out


def test_the_report_ranks_files_and_names_the_costly_phase(tmp_path):
    code, out = make_report(tmp_path, timings(), timings("frontend", 20.0))
    assert code == 0
    summary = (out / "summary.md").read_text(encoding="utf-8")
    assert summary.index("backend") < summary.index("frontend")  # the slowest suite first
    assert summary.index("a.py") < summary.index("b.py")
    assert "| setup | 60.0 | 60% |" in summary
    data = json.loads((out / "suites.json").read_text(encoding="utf-8"))
    assert data["meta"] == {"commit": COMMIT, "started_at": "2026-12-26T10:11:12Z"}
    assert data["suites"]["backend"]["wall_s"] == 100.0


def test_a_comparison_shows_what_changed(tmp_path):
    _, before = make_report(tmp_path, timings(wall=100.0), out="before")
    code, after = make_report(
        tmp_path, timings(wall=40.0), out="after", extra=["--against", str(before / "suites.json")]
    )
    assert code == 0
    assert "| backend | 100.0 | 40.0 | -60% |" in (after / "summary.md").read_text(encoding="utf-8")


def test_a_failed_suite_says_that_its_times_may_be_short(tmp_path):
    _, out = make_report(tmp_path, timings(passed=False))
    assert "did not pass" in (out / "summary.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("bad", [{"schema": 2}, {"files": []}, {"wall_s": "long"}])
def test_an_invalid_timing_file_is_refused(tmp_path, bad):
    code, out = make_report(tmp_path, timings() | bad)
    assert code == 2 and not out.exists()


def test_suite_reports_are_filed_beside_the_measured_runs(tmp_path):
    _, out = make_report(tmp_path, timings(), timings("frontend", 20.0))
    data = tmp_path / "data"
    data.mkdir()
    filed = publish.publish_suites(out, data)
    assert filed == data / "suites" / "20261226T101112Z-c0ffee123456"
    assert (data / "latest-suites" / "summary.md").exists()
    index = (data / "README.md").read_text(encoding="utf-8")
    assert "backend 1.7 min" in index and "frontend 0.3 min" in index
    with pytest.raises(publish.PublishError, match="already published"):
        publish.publish_suites(out, data)


def test_every_local_and_ci_test_run_is_timed():
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    backend = compose.split("\n  backend-test:\n", 1)[1].split("\n  frontend-test:\n", 1)[0]
    frontend = compose.split("\n  frontend-test:\n", 1)[1].split("\n  backend-dev:\n", 1)[0]
    assert "PYTEST_ADDOPTS: -p pytest_timings" in backend
    assert "--reporter=/suites/vitest-timings.mjs" in frontend
    for service in (backend, frontend):
        assert "./perf/suites:/suites:ro" in service
        assert "./perf/results/suites:/suite-times" in service

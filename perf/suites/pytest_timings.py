"""A pytest plugin that writes how long each test file took, and in which phase.

docker-compose.yml loads it into every `backend-test` run and names the file in
SUITE_TIMES. It only observes: whatever goes wrong here, the suite's verdict stands.
Setup is the fixtures: a database or a migration that a file pays for before its first test.
"""

import json
import os
import time
from collections import defaultdict
from pathlib import Path


def pytest_configure(config):
    out = os.environ.get("SUITE_TIMES")
    # A pytest-xdist worker reports to the controller, which writes for all of them.
    if out and not hasattr(config, "workerinput"):
        config.pluginmanager.register(SuiteTimings(Path(out)), "fanwire-suite-timings")


class SuiteTimings:
    def __init__(self, out):
        self.out = out
        self.started_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        self.start = time.perf_counter()
        self.phases = defaultdict(lambda: defaultdict(float))
        self.tests = defaultdict(float)

    def pytest_runtest_logreport(self, report):
        file = report.nodeid.split("::", 1)[0]
        self.phases[file][report.when] += report.duration
        self.tests[report.nodeid] += report.duration

    def pytest_terminal_summary(self, terminalreporter, exitstatus):
        try:
            self.out.parent.mkdir(parents=True, exist_ok=True)
            self.out.write_text(json.dumps(self._timings(exitstatus)), encoding="utf-8")
        except OSError as error:
            terminalreporter.write_line(f"no suite timings: {error}")

    def _timings(self, exitstatus):
        counts = defaultdict(int)
        for test in self.tests:
            counts[test.split("::", 1)[0]] += 1
        return {
            "schema": 1,
            "suite": self.out.stem,
            "passed": int(exitstatus) == 0,
            "started_at": self.started_at,
            "wall_s": round(time.perf_counter() - self.start, 3),
            "files": [
                {
                    "file": file,
                    "tests": counts[file],
                    "phases": {name: round(value, 4) for name, value in phases.items()},
                }
                for file, phases in self.phases.items()
            ],
            "tests": [
                {"id": test, "file": test.split("::", 1)[0], "seconds": round(value, 4)}
                for test, value in self.tests.items()
            ],
        }

"""The warm-up's waits overlap, and one log line says how long each step took.

In production (19 to 26 December 2026) init took a p50 of 2.2 s and importing the code about
1 s of it. The rest was these steps one after another, and nothing recorded which one.
"""

import threading
import time

from tests.test_cold_start import cold_start, fakes  # noqa: F401 -- fixtures

STEPS = {"settings", "database", "jwks", "clients"}


def test_the_database_and_the_key_set_are_waited_for_at_the_same_time(cold_start, monkeypatch):  # noqa: F811
    both = threading.Barrier(2, timeout=5)
    done = []

    def meet(name):
        both.wait()  # raises unless the other step is running too
        done.append(name)

    monkeypatch.setattr(cold_start, "_warm_database", lambda: meet("database"))
    monkeypatch.setattr(cold_start, "_warm_jwks", lambda: meet("jwks"))
    cold_start.warm_up()
    assert sorted(done) == ["database", "jwks"]


def test_the_settings_come_first_and_everything_is_ready_when_it_returns(cold_start, monkeypatch):  # noqa: F811
    order = []
    for name in STEPS:
        monkeypatch.setattr(cold_start, f"_warm_{name}", lambda name=name: order.append(name))
    monkeypatch.setattr(
        cold_start, "_warm_database", lambda: (time.sleep(0.2), order.append("database"))
    )
    cold_start.warm_up()
    assert order[0] == "settings"
    assert set(order) == STEPS


def test_one_line_reports_every_steps_time_even_when_one_fails(fakes, cold_start):  # noqa: F811
    fakes.fail_jwks = True
    cold_start.warm_up()
    lines = [
        kwargs["extra"]
        for level, args, kwargs in fakes.logger.records
        if level == "info" and args == ("cold start",)
    ]
    assert len(lines) == 1
    assert set(lines[0]) == {"load_cpu_ms", "warm_up_ms"} | {f"{step}_ms" for step in STEPS}
    assert all(isinstance(value, int) and value >= 0 for value in lines[0].values())

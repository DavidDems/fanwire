"""A migration in one test must not switch off the app's logging for the next one.

`alembic/env.py` calls `fileConfig`, which disables every logger that already exists. Which
file runs next on a worker changes from run to run, so no test may rely on the order.
"""

import logging

import pytest

LOGGER = logging.getLogger("app.logging_isolation")


@pytest.fixture(scope="module", autouse=True)
def _an_earlier_migration():
    LOGGER.disabled = True


@pytest.mark.parametrize("_time", ["first", "second"])
def test_the_apps_loggers_are_on_for_every_test(caplog, _time):
    LOGGER.warning("heard")
    assert caplog.messages == ["heard"]
    LOGGER.disabled = True  # what a migration inside this test would do

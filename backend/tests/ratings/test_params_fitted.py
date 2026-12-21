"""`app.ratings.params` re-exports the fitted constants when constants.py exists (RATINGS-002)."""

from __future__ import annotations

import importlib.util

from app.ratings import params
from app.ratings.params import DEFAULT_PARAMS, STARTING_PARAMS


def test_default_params_are_the_fitted_ones_exactly_when_constants_py_exists():
    exists = importlib.util.find_spec("app.ratings.constants") is not None
    assert params.FITTED is exists
    if not exists:
        assert DEFAULT_PARAMS is STARTING_PARAMS

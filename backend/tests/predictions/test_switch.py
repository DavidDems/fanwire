"""PREDICTIONS-001: the PREDICTIONS_ENABLED switch and the stub bodies.

One router-level dependency, app.predictions.dependencies.
require_predictions_enabled, answers 404 {"detail": "Not Found"} -- what an
unknown path answers -- on every predictions route while the flag is off,
before auth, body validation or any database session. With the flag on, the
routes answer their stub bodies until later units fill them.

Settings is never built from the environment here: get_settings is overridden
with an explicit Settings, as the brief says.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.dependencies import get_session, get_settings
from app.main import app
from app.settings import Settings
from app.users.auth import FakeTokenVerifier, VerifiedIdentity
from app.users.dependencies import (
    get_optional_current_user,
    get_own_account,
    get_token_verifier,
)
from app.users.models import User

_GAME = 22600001

# (method, url, json body or None) -- every predictions route, as the spec names it.
_ROUTES = [
    ("GET", "/predictions/games?season=2026-27", None),
    ("GET", f"/predictions/games/{_GAME}", None),
    ("PUT", f"/predictions/picks/{_GAME}", {"side": "home"}),
    ("DELETE", f"/predictions/picks/{_GAME}", None),
    ("GET", "/predictions/me/picks", None),
    ("GET", "/predictions/users/1/record", None),
    ("GET", "/predictions/leaderboards?period=season&key=2026-27", None),
    ("GET", "/predictions/model", None),
]

_NOT_FOUND = {"detail": "Not Found"}
_RECENT_AUTH_TIME = int(datetime.now(UTC).timestamp())


def _settings(*, enabled: bool) -> Settings:
    settings = Settings(
        database_url="postgresql+psycopg://unused", _env_file=None, predictions_enabled=enabled
    )
    # Settings ignores unknown keys, so without the field this would silently
    # build a Settings with no switch at all.
    assert settings.predictions_enabled is enabled
    return settings


def _user(*, deactivated: bool = False) -> User:
    return User(
        id=1,
        cognito_sub="predictions-test-sub",
        username="picker",
        date_of_birth=date(1990, 1, 1),
        deleted_at=datetime(2026, 1, 2, tzinfo=UTC) if deactivated else None,
    )


@pytest.fixture()
def overrides() -> Iterator[dict]:
    """app.main's dependency_overrides, restored after the test."""
    saved = dict(app.dependency_overrides)
    try:
        yield app.dependency_overrides
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(saved)


@pytest.fixture()
def session_calls(overrides) -> list[str]:
    """get_session overridden with a function that fails the test if called."""
    calls: list[str] = []

    def _no_session():
        calls.append("get_session")
        pytest.fail("get_session was resolved on a disabled predictions route")

    overrides[get_session] = _no_session
    return calls


@pytest.fixture()
def disabled(overrides, session_calls) -> Callable[[], TestClient]:
    """Flag off; get_session fails the test if anything resolves it."""

    def client() -> TestClient:
        settings = _settings(enabled=False)
        overrides[get_settings] = lambda: settings
        return TestClient(app)

    return client


@pytest.fixture()
def enabled(overrides) -> Callable[[], TestClient]:
    """Flag on. No database: the stubs never touch one, and auth is faked."""

    def client() -> TestClient:
        settings = _settings(enabled=True)
        overrides[get_settings] = lambda: settings
        overrides[get_session] = lambda: None
        overrides[get_token_verifier] = lambda: FakeTokenVerifier(None)
        return TestClient(app)

    return client


def _send(client: TestClient, method: str, url: str, body, headers=None):
    return client.request(method, url, json=body, headers=headers or {})


# ------------------------------------------------------------- the dependency


def test_require_predictions_enabled_raises_404_not_found_when_off():
    from app.predictions.dependencies import require_predictions_enabled

    with pytest.raises(HTTPException) as caught:
        require_predictions_enabled(_settings(enabled=False))
    assert caught.value.status_code == 404
    assert caught.value.detail == "Not Found"


def test_require_predictions_enabled_passes_when_on():
    from app.predictions.dependencies import require_predictions_enabled

    assert require_predictions_enabled(_settings(enabled=True)) is None


def test_the_switch_is_one_router_level_dependency():
    from app.predictions.dependencies import require_predictions_enabled
    from app.predictions.routes import router

    assert router.prefix == "/predictions"
    assert router.tags == ["predictions"]
    assert [d.dependency for d in router.dependencies] == [require_predictions_enabled]


def _dependency_calls(dependant) -> list:
    calls = []
    for sub in dependant.dependencies:
        calls.append(sub.call)
        calls.extend(_dependency_calls(sub))
    return calls


def test_no_route_repeats_the_check():
    from app.predictions.dependencies import require_predictions_enabled
    from app.predictions.routes import router

    routes = [route for route in router.routes if hasattr(route, "dependant")]
    assert len(routes) == 8
    for route in routes:
        calls = _dependency_calls(route.dependant)
        assert calls.count(require_predictions_enabled) == 1, route.path


# ---------------------------------------------------------------- flag off


@pytest.mark.parametrize(("method", "url", "body"), _ROUTES)
def test_flag_off_answers_not_found_with_no_token(disabled, session_calls, method, url, body):
    response = _send(disabled(), method, url, body)
    assert response.status_code == 404
    assert response.json() == _NOT_FOUND
    assert session_calls == []


@pytest.mark.parametrize(("method", "url", "body"), _ROUTES)
def test_flag_off_answers_not_found_with_a_valid_token(
    disabled, overrides, session_calls, method, url, body
):
    overrides[get_token_verifier] = lambda: FakeTokenVerifier(
        VerifiedIdentity(sub="predictions-test-sub", auth_time=_RECENT_AUTH_TIME)
    )
    response = _send(disabled(), method, url, body, {"Authorization": "Bearer predictions-token"})
    assert response.status_code == 404
    assert response.json() == _NOT_FOUND
    assert session_calls == []


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer predictions-token"}])
def test_flag_off_answers_not_found_to_a_bad_side(disabled, overrides, session_calls, headers):
    overrides[get_token_verifier] = lambda: FakeTokenVerifier(
        VerifiedIdentity(sub="predictions-test-sub", auth_time=_RECENT_AUTH_TIME)
    )
    response = disabled().put(
        f"/predictions/picks/{_GAME}", json={"side": "middle"}, headers=headers
    )
    assert response.status_code == 404
    assert response.json() == _NOT_FOUND
    assert session_calls == []


def test_flag_off_route_is_still_in_the_schema(disabled):
    paths = disabled().get("/openapi.json").json()["paths"]
    assert "/predictions/model" in paths


# ----------------------------------------------------------------- flag on


def test_flag_on_model_is_all_null(enabled):
    response = enabled().get("/predictions/model")
    assert response.status_code == 200
    assert response.json() == {
        "key": None,
        "name": None,
        "description": None,
        "mov_formula_verified": None,
        "backtest": None,
        "live": None,
    }


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
def test_flag_on_pick_write_without_a_token_is_401(enabled, method):
    body = {"side": "home"} if method == "PUT" else None
    response = enabled().request(method, f"/predictions/picks/{_GAME}", json=body)
    assert response.status_code == 401


def test_flag_on_my_picks_without_a_token_is_401(enabled):
    assert enabled().get("/predictions/me/picks").status_code == 401


def test_flag_on_put_pick_by_a_deactivated_caller_is_403(enabled, overrides):
    overrides[get_own_account] = lambda: _user(deactivated=True)
    response = enabled().put(f"/predictions/picks/{_GAME}", json={"side": "home"})
    assert response.status_code == 403
    assert response.json() == {"detail": "account_deactivated"}


def test_flag_on_put_pick_with_a_bad_side_is_422(enabled, overrides):
    overrides[get_own_account] = lambda: _user()
    response = enabled().put(f"/predictions/picks/{_GAME}", json={"side": "middle"})
    assert response.status_code == 422


@pytest.mark.parametrize(
    "url",
    [
        "/predictions/games",
        "/predictions/games?season=2026",
        "/predictions/leaderboards?key=2026-27",
        "/predictions/leaderboards?period=week&key=2026-27",
        "/predictions/me/picks?before_id=0",
        "/predictions/me/picks?state=won",
    ],
)
def test_flag_on_bad_query_is_422(enabled, overrides, url):
    overrides[get_own_account] = lambda: _user()
    assert enabled().get(url).status_code == 422


# ------------------------------------------------------------- stub bodies


def test_stub_games_is_empty(enabled):
    response = enabled().get("/predictions/games?season=2026-27")
    assert response.status_code == 200
    assert response.json() == {"games": []}


def test_stub_game_is_not_found(enabled):
    response = enabled().get(f"/predictions/games/{_GAME}")
    assert response.status_code == 404
    assert response.json() == {"detail": "Game not found"}


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
def test_stub_pick_writes_are_game_not_found(enabled, overrides, method):
    overrides[get_own_account] = lambda: _user()
    body = {"side": "away"} if method == "PUT" else None
    response = enabled().request(method, f"/predictions/picks/{_GAME}", json=body)
    assert response.status_code == 404
    assert response.json() == {"detail": "Game not found"}


def test_stub_my_picks_is_an_empty_last_page(enabled, overrides):
    overrides[get_own_account] = lambda: _user()
    response = enabled().get("/predictions/me/picks")
    assert response.status_code == 200
    assert response.json() == {"picks": [], "next_before_id": None}


def test_stub_record_is_zeros(enabled):
    response = enabled().get("/predictions/users/1/record")
    assert response.status_code == 200
    assert response.json() == {
        "won": 0,
        "lost": 0,
        "voided": 0,
        "points": 0,
        "accuracy": None,
        "vs_model": {"won": 0, "lost": 0},
    }


@pytest.mark.parametrize(
    ("query", "minimum"),
    [
        ("board=points&period=month&key=2026-11&scope=global", 15),
        ("period=month&key=2026-11", 15),
        ("board=points&period=season&key=2026-27&scope=global", 50),
        ("period=season&key=2026-27", 50),
        ("board=beat_model&period=season&key=2026-27&scope=global", 10),
    ],
)
def test_stub_global_leaderboard_minimum(enabled, query, minimum):
    response = enabled().get(f"/predictions/leaderboards?{query}")
    assert response.status_code == 200
    assert response.json() == {
        "entries": [],
        "me": None,
        "minimum": minimum,
        "model_row": None,
        "next_before_rank": None,
    }


@pytest.mark.parametrize(
    "query",
    [
        "board=points&period=month&key=2026-11&scope=following",
        "board=points&period=season&key=2026-27&scope=following",
        "board=beat_model&period=season&key=2026-27&scope=following",
    ],
)
def test_stub_following_leaderboard_minimum_is_zero(enabled, overrides, query):
    overrides[get_optional_current_user] = lambda: _user()
    response = enabled().get(f"/predictions/leaderboards?{query}")
    assert response.status_code == 200
    assert response.json() == {
        "entries": [],
        "me": None,
        "minimum": 0,
        "model_row": None,
        "next_before_rank": None,
    }

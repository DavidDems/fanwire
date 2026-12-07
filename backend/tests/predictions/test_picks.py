"""PREDICTIONS-003: PUT and DELETE /predictions/picks/{nba_game_id}.

Real routes with PREDICTIONS_ENABLED on, against testcontainers Postgres.
The app's session runs on the fixed-clock engine (tests/predictions/
db_clock.py), so the lock and the stored timestamps are against the instant
the test sets; fixtures are written with the normal engine.

PUT, in order: 404 "Game not found" (absent from game_outcomes); 409
pick_locked for a final game whatever the schedule says; 409
teams_not_decided; 429 "pick rate limit exceeded"; then one statement writes
the pick only while now() < lock_at, and no row written is 409 pick_locked.

DELETE: 404, 409 for a final game, otherwise the open row is hard-deleted
before the lock (204); nothing deleted is 409 at or after the lock and 204
before it. DELETE is not rate-limited.

The caller is injected by overriding app.users.dependencies.get_own_account
with a seeded User row (get_current_user still applies the deactivated check).
"""

from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from threading import Barrier
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db import make_session_factory
from app.dependencies import get_event_bus, get_session, get_settings
from app.eventbus import InMemoryEventPublisher, PostEventBus
from app.main import app
from app.predictions.dependencies import get_pick_rate_limiter
from app.predictions.rate_limit import FakePickRateLimiter
from app.settings import Settings
from app.users.auth import FakeTokenVerifier
from app.users.dependencies import get_own_account, get_token_verifier
from tests.predictions import db_clock, support

GAME = 22600101
# 2027-01-15 19:30 US Eastern (EST) is 2027-01-16T00:30Z.
STARTS = datetime(2027, 1, 15, 19, 30)
LOCK = datetime(2027, 1, 16, 0, 30, tzinfo=UTC)
EARLY = LOCK - timedelta(days=1)

_NOT_FOUND = {"detail": "Game not found"}
_LOCKED = {"detail": "pick_locked"}
_UNDECIDED = {"detail": "teams_not_decided"}
_LIMITED = {"detail": "pick rate limit exceeded"}
_PICK_OUT_KEYS = {
    "id",
    "nba_game_id",
    "season",
    "game_date",
    "side",
    "picked_team_id",
    "points_if_correct",
    "model_prob",
    "status",
    "created_at",
    "updated_at",
    "settled_at",
}


@pytest.fixture(scope="module")
def db(postgres_url):
    db = support.create_schema(postgres_url)
    yield db
    support.drop_schema(db)


@pytest.fixture()
def world(db):
    support.reset(db.engine)
    home, away = support.add_teams(db.engine)
    return SimpleNamespace(
        engine=db.engine,
        clock=db.clock,
        home=home,
        away=away,
        picker=support.add_user(db.engine, "picker"),
        other=support.add_user(db.engine, "other"),
        model_id=support.add_model(db.engine, "elo-v1", featured=True),
    )


@pytest.fixture()
def api(world):
    """A client on the real routes; `api.caller` is the signed-in User."""
    saved = dict(app.dependency_overrides)
    factory = make_session_factory(world.clock)
    settings = Settings(
        database_url="postgresql+psycopg://unused", _env_file=None, predictions_enabled=True
    )
    state = SimpleNamespace(caller=world.picker)

    def _session():
        with factory() as session:
            yield session

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_token_verifier] = lambda: FakeTokenVerifier(None)
    app.dependency_overrides[get_own_account] = lambda: state.caller
    client = TestClient(app)

    def put(side="home", game=GAME, at=None):
        if at is not None:
            db_clock.set_clock(world.engine, at)
        return client.put(f"/predictions/picks/{game}", json={"side": side})

    def delete(game=GAME, at=None):
        if at is not None:
            db_clock.set_clock(world.engine, at)
        return client.delete(f"/predictions/picks/{game}")

    try:
        yield SimpleNamespace(client=client, state=state, put=put, delete=delete)
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(saved)


def _schedule(world, game=GAME, starts=STARTS, **kwargs) -> None:
    kwargs.setdefault("home", world.home)
    kwargs.setdefault("away", world.away)
    support.add_scheduled(world.engine, game, starts, **kwargs)


def _predict(world, prob: str, *, game=GAME, tipoff=LOCK, model_id=None, status="open") -> int:
    return support.add_prediction(
        world.engine,
        model_id=model_id or world.model_id,
        nba_game_id=game,
        home=world.home,
        away=world.away,
        tipoff_at=tipoff,
        home_win_prob=prob,
        status=status,
    )


def _rows(world, user=None, game=GAME) -> list:
    return support.picks_of(world.engine, (user or world.picker).id, game)


def _instant(value: str) -> datetime:
    return datetime.fromisoformat(value)


# ------------------------------------------------------------- the lock


def test_one_second_before_the_lock_is_200(world, api):
    _schedule(world)
    response = api.put(at=LOCK - timedelta(seconds=1))
    assert response.status_code == 200, response.text
    assert len(_rows(world)) == 1


@pytest.mark.parametrize(
    "at",
    [LOCK, LOCK + timedelta(seconds=1), LOCK + timedelta(hours=3)],
    ids=["at", "after", "later"],
)
def test_at_or_after_the_lock_is_pick_locked(world, api, at):
    _schedule(world)
    response = api.put(at=at)
    assert response.status_code == 409
    assert response.json() == _LOCKED
    assert _rows(world) == []


@pytest.mark.parametrize(
    ("starts", "time_tbd", "season", "lock", "game_date"),
    [
        (
            datetime(2027, 3, 14),
            True,
            "2026-27",
            datetime(2027, 3, 14, 5, 0, tzinfo=UTC),
            date(2027, 3, 14),
        ),
        (
            datetime(2027, 11, 7),
            True,
            "2027-28",
            datetime(2027, 11, 7, 4, 0, tzinfo=UTC),
            date(2027, 11, 7),
        ),
        (
            datetime(2027, 3, 14, 19, 30),
            False,
            "2026-27",
            datetime(2027, 3, 14, 23, 30, tzinfo=UTC),
            date(2027, 3, 14),
        ),
        (
            datetime(2027, 11, 7, 19, 30),
            False,
            "2027-28",
            datetime(2027, 11, 8, 0, 30, tzinfo=UTC),
            date(2027, 11, 7),
        ),
    ],
    ids=["tbd_2027-03-14", "tbd_2027-11-07", "evening_2027-03-14", "evening_2027-11-07"],
)
def test_the_lock_on_both_2027_dst_switch_days(
    world, api, starts, time_tbd, season, lock, game_date
):
    _schedule(world, starts=starts, time_tbd=time_tbd, season=season)

    locked = api.put(at=lock)
    assert locked.status_code == 409
    assert locked.json() == _LOCKED

    response = api.put(at=lock - timedelta(seconds=1))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["season"] == season
    assert body["game_date"] == game_date.isoformat()
    (row,) = _rows(world)
    assert row.game_date == game_date
    assert row.season == season


def test_a_final_game_whose_schedule_is_in_the_future_is_pick_locked(world, api):
    _schedule(world, starts=datetime(2027, 2, 1, 19, 30))
    support.add_final(world.engine, GAME, STARTS, home=world.home, away=world.away)
    response = api.put(at=EARLY)
    assert response.status_code == 409
    assert response.json() == _LOCKED
    assert _rows(world) == []


def test_a_final_game_with_no_schedule_row_is_pick_locked(world, api):
    support.add_final(world.engine, GAME, STARTS, home=world.home, away=world.away)
    response = api.put(at=EARLY)
    assert response.status_code == 409
    assert response.json() == _LOCKED


def test_a_change_after_the_lock_leaves_the_pick_as_it_was(world, api):
    _schedule(world)
    assert api.put("home", at=EARLY).status_code == 200
    (before,) = _rows(world)

    response = api.put("away", at=LOCK)
    assert response.status_code == 409
    assert response.json() == _LOCKED
    assert _rows(world) == [before]


def test_a_settled_pick_is_never_rewritten(world, api):
    _schedule(world)
    support.add_pick(
        world.engine,
        user_id=world.picker.id,
        nba_game_id=GAME,
        team_id=world.home,
        status="won",
        updated_at=EARLY - timedelta(days=2),
        settled_at=EARLY - timedelta(days=1),
    )
    (before,) = _rows(world)
    response = api.put("away", at=EARLY)
    assert response.status_code == 409
    assert response.json() == _LOCKED
    assert _rows(world) == [before]


# ------------------------------------------------------- refusals and order


def test_an_unknown_game_is_404(world, api):
    response = api.put(at=EARLY)
    assert response.status_code == 404
    assert response.json() == _NOT_FOUND


@pytest.mark.parametrize("undecided", ["home", "away", "both"])
def test_a_scheduled_game_with_an_undecided_team_is_teams_not_decided(world, api, undecided):
    _schedule(
        world,
        home=None if undecided in ("home", "both") else world.home,
        away=None if undecided in ("away", "both") else world.away,
    )
    response = api.put(at=EARLY)
    assert response.status_code == 409
    assert response.json() == _UNDECIDED
    assert _rows(world) == []


def test_over_the_limit_is_429_and_writes_nothing(world, api):
    _schedule(world)
    app.dependency_overrides[get_pick_rate_limiter] = lambda: FakePickRateLimiter(False)
    response = api.put(at=EARLY)
    assert response.status_code == 429
    assert response.json() == _LIMITED
    assert _rows(world) == []


def test_the_limiter_comes_after_404_and_both_409s_and_before_the_lock(world, api):
    app.dependency_overrides[get_pick_rate_limiter] = lambda: FakePickRateLimiter(False)
    _schedule(world, game=GAME + 1, home=None)
    support.add_final(world.engine, GAME + 2, STARTS, home=world.home, away=world.away)
    _schedule(world)
    db_clock.set_clock(world.engine, EARLY)

    assert api.put(game=GAME + 9).json() == _NOT_FOUND
    assert api.put(game=GAME + 2).json() == _LOCKED
    assert api.put(game=GAME + 1).json() == _UNDECIDED
    assert api.put(game=GAME).json() == _LIMITED
    assert api.put(game=GAME, at=LOCK).json() == _LIMITED


def test_the_real_limiter_refuses_at_300_rows_in_the_hour(world, api):
    _schedule(world)
    db_clock.set_clock(world.engine, EARLY)
    with world.engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO picks (user_id, nba_game_id, season, game_date, picked_side, "
                "picked_team_id, points_if_correct, status, created_at, updated_at) "
                "SELECT :u, 22700000 + i, '2026-27', DATE '2027-01-15', 'home', :t, 10, 'open', "
                ":at, :at FROM generate_series(1, 300) AS i"
            ),
            {"u": world.picker.id, "t": world.home, "at": EARLY - timedelta(minutes=5)},
        )
    response = api.put()
    assert response.status_code == 429
    assert response.json() == _LIMITED


def test_a_guest_is_401(world, api):
    _schedule(world)
    del app.dependency_overrides[get_own_account]
    db_clock.set_clock(world.engine, EARLY)
    assert api.put().status_code == 401
    assert api.delete().status_code == 401
    assert _rows(world) == []


def test_a_deactivated_user_is_403(world, api):
    _schedule(world)
    api.state.caller = support.add_user(world.engine, "gone", deactivated=True)
    db_clock.set_clock(world.engine, EARLY)
    for response in (api.put(), api.delete()):
        assert response.status_code == 403
        assert response.json() == {"detail": "account_deactivated"}
    assert _rows(world, api.state.caller) == []


@pytest.mark.parametrize("body", [{"side": "middle"}, {"side": "HOME"}, {}, None])
def test_a_bad_side_is_422(world, api, body):
    _schedule(world)
    db_clock.set_clock(world.engine, EARLY)
    response = api.client.put(f"/predictions/picks/{GAME}", json=body)
    assert response.status_code == 422
    assert _rows(world) == []


# --------------------------------------------------------- stored values


@pytest.mark.parametrize(
    ("side", "prob", "points", "team"),
    [("home", Decimal("0.6250"), 10, "home"), ("away", Decimal("0.3750"), 13, "away")],
)
def test_the_pick_stores_the_featured_prediction_in_force(world, api, side, prob, points, team):
    _schedule(world)
    prediction_id = _predict(world, "0.6250")
    response = api.put(side, at=EARLY)
    assert response.status_code == 200, response.text

    (row,) = _rows(world)
    assert row.picked_side == side
    assert row.picked_team_id == getattr(world, team)
    assert row.model_prediction_id == prediction_id
    assert row.model_prob == prob
    assert row.points_if_correct == points
    assert row.status == "open"
    assert row.season == "2026-27"
    assert row.game_date == date(2027, 1, 15)
    assert row.settled_at is None
    # now() in the statement: the fixed clock, never Python's or the real one.
    assert row.created_at == EARLY
    assert row.updated_at == EARLY


def test_an_upset_pick_scores_the_bonus(world, api):
    _schedule(world)
    _predict(world, "0.8000")
    assert api.put("away", at=EARLY).status_code == 200
    (row,) = _rows(world)
    assert row.model_prob == Decimal("0.2000")
    assert row.points_if_correct == 16


def test_with_no_prediction_the_pick_is_worth_10_and_has_no_model(world, api):
    _schedule(world)
    response = api.put("away", at=EARLY)
    assert response.status_code == 200
    assert response.json()["model_prob"] is None
    assert response.json()["points_if_correct"] == 10
    (row,) = _rows(world)
    assert row.model_prediction_id is None
    assert row.model_prob is None
    assert row.points_if_correct == 10


def test_only_the_featured_models_prediction_counts(world, api):
    _schedule(world)
    other_model = support.add_model(world.engine, "other-v1", featured=False)
    _predict(world, "0.1000", model_id=other_model)
    assert api.put("home", at=EARLY).status_code == 200
    (row,) = _rows(world)
    assert row.model_prediction_id is None
    assert row.points_if_correct == 10


def test_a_void_prediction_is_never_the_one_in_force(world, api):
    _schedule(world)
    _predict(world, "0.1000", status="void")
    assert api.put("home", at=EARLY).status_code == 200
    (row,) = _rows(world)
    assert row.model_prediction_id is None
    assert row.model_prob is None

    live = _predict(world, "0.3000")
    assert api.put("home", at=EARLY + timedelta(minutes=1)).status_code == 200
    (row,) = _rows(world)
    assert row.model_prediction_id == live
    assert row.model_prob == Decimal("0.3000")
    assert row.points_if_correct == 14


def test_200_returns_the_written_row_as_pick_out(world, api):
    _schedule(world)
    _predict(world, "0.6250")
    response = api.put("away", at=EARLY)
    assert response.status_code == 200
    body = response.json()
    (row,) = _rows(world)
    assert set(body) == _PICK_OUT_KEYS
    assert body["id"] == row.id
    assert body["nba_game_id"] == GAME
    assert body["season"] == "2026-27"
    assert body["game_date"] == "2027-01-15"
    assert body["side"] == "away"
    assert body["picked_team_id"] == world.away
    assert body["points_if_correct"] == 13
    assert isinstance(body["model_prob"], float)
    assert body["model_prob"] == 0.375
    assert body["status"] == "open"
    assert _instant(body["created_at"]) == EARLY
    assert _instant(body["updated_at"]) == EARLY
    assert body["settled_at"] is None


# -------------------------------------------------------------- re-picks


def test_a_re_pick_keeps_the_id_and_rewrites_the_side(world, api):
    _schedule(world)
    _predict(world, "0.6250")
    first = api.put("home", at=EARLY).json()
    later = EARLY + timedelta(hours=1)

    response = api.put("away", at=later)
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == first["id"]
    assert body["side"] == "away"
    assert body["picked_team_id"] == world.away
    assert body["model_prob"] == 0.375
    assert body["points_if_correct"] == 13
    assert _instant(body["created_at"]) == EARLY
    assert _instant(body["updated_at"]) == later

    (row,) = _rows(world)
    assert row.id == first["id"]
    assert row.picked_side == "away"
    assert row.picked_team_id == world.away
    assert row.model_prob == Decimal("0.3750")
    assert row.points_if_correct == 13
    assert row.created_at == EARLY
    assert row.updated_at == later


def test_a_re_pick_after_the_prediction_was_refreshed_stores_the_new_p(world, api):
    _schedule(world)
    prediction_id = _predict(world, "0.6000")
    assert api.put("home", at=EARLY).json()["points_if_correct"] == 10

    # A refresh before tip-off, on the fixed clock (the freeze trigger reads now()).
    with world.clock.begin() as conn:
        conn.execute(
            text("UPDATE model_predictions SET home_win_prob = 0.3000 WHERE id = :id"),
            {"id": prediction_id},
        )
    response = api.put("home", at=EARLY + timedelta(minutes=5))
    assert response.status_code == 200
    assert response.json()["model_prob"] == 0.3
    assert response.json()["points_if_correct"] == 14
    (row,) = _rows(world)
    assert row.model_prediction_id == prediction_id
    assert row.model_prob == Decimal("0.3000")
    assert row.points_if_correct == 14


def test_a_void_pick_on_a_rescheduled_game_accepts_a_new_pick(world, api):
    _schedule(world)
    void_id = support.add_pick(
        world.engine,
        user_id=world.picker.id,
        nba_game_id=GAME,
        team_id=world.home,
        status="void",
        updated_at=EARLY - timedelta(days=1),
        settled_at=EARLY - timedelta(hours=1),
    )
    (void_before,) = _rows(world)
    # Postponed: the game moves a week later; the clock is past its old tip-off.
    support.move_scheduled(world.engine, GAME, STARTS + timedelta(days=7))

    response = api.put("away", at=LOCK + timedelta(days=1))
    assert response.status_code == 200, response.text
    assert response.json()["id"] != void_id
    assert response.json()["status"] == "open"

    rows = _rows(world)
    assert len(rows) == 2
    assert rows[0] == void_before
    assert rows[1].status == "open"
    assert rows[1].picked_side == "away"
    assert rows[1].game_date == date(2027, 1, 22)


def test_one_users_pick_never_touches_anothers(world, api):
    _schedule(world)
    api.state.caller = world.other
    other = api.put("home", at=EARLY).json()
    api.state.caller = world.picker
    mine = api.put("away", at=EARLY).json()
    assert mine["id"] != other["id"]
    (other_row,) = _rows(world, world.other)
    assert other_row.picked_side == "home"


# ---------------------------------------------------------------- DELETE


def test_delete_before_the_lock_is_204_and_the_row_is_gone(world, api):
    _schedule(world)
    assert api.put(at=EARLY).status_code == 200
    response = api.delete(at=LOCK - timedelta(seconds=1))
    assert response.status_code == 204
    assert response.content == b""
    assert _rows(world) == []


def test_a_second_delete_is_204(world, api):
    _schedule(world)
    assert api.put(at=EARLY).status_code == 200
    assert api.delete().status_code == 204
    assert api.delete().status_code == 204
    assert _rows(world) == []


def test_delete_with_no_pick_before_the_lock_is_204(world, api):
    _schedule(world)
    assert api.delete(at=EARLY).status_code == 204


@pytest.mark.parametrize("at", [LOCK, LOCK + timedelta(hours=2)], ids=["at", "after"])
def test_delete_at_or_after_the_lock_is_409_and_the_row_stays(world, api, at):
    _schedule(world)
    assert api.put(at=EARLY).status_code == 200
    (before,) = _rows(world)
    response = api.delete(at=at)
    assert response.status_code == 409
    assert response.json() == _LOCKED
    assert _rows(world) == [before]


def test_delete_with_no_pick_after_the_lock_is_409(world, api):
    _schedule(world)
    response = api.delete(at=LOCK)
    assert response.status_code == 409
    assert response.json() == _LOCKED


def test_delete_of_an_unknown_game_is_404(world, api):
    response = api.delete(at=EARLY)
    assert response.status_code == 404
    assert response.json() == _NOT_FOUND


def test_delete_of_a_final_game_is_409_whatever_the_schedule(world, api):
    _schedule(world, starts=datetime(2027, 2, 1, 19, 30))
    support.add_final(world.engine, GAME, STARTS, home=world.home, away=world.away)
    response = api.delete(at=EARLY)
    assert response.status_code == 409
    assert response.json() == _LOCKED


def test_delete_never_removes_a_settled_pick(world, api):
    _schedule(world)
    support.add_pick(
        world.engine,
        user_id=world.picker.id,
        nba_game_id=GAME,
        team_id=world.home,
        status="won",
        updated_at=EARLY - timedelta(days=2),
        settled_at=EARLY - timedelta(days=1),
    )
    (before,) = _rows(world)
    assert api.delete(at=EARLY).status_code == 204
    assert _rows(world) == [before]


def test_delete_never_removes_another_users_pick(world, api):
    _schedule(world)
    api.state.caller = world.other
    assert api.put(at=EARLY).status_code == 200
    (theirs,) = _rows(world, world.other)

    api.state.caller = world.picker
    assert api.put(at=EARLY).status_code == 200
    assert api.delete().status_code == 204
    assert api.delete().status_code == 204

    assert _rows(world) == []
    assert _rows(world, world.other) == [theirs]


def test_delete_is_not_rate_limited(world, api):
    _schedule(world)
    assert api.put(at=EARLY).status_code == 200
    app.dependency_overrides[get_pick_rate_limiter] = lambda: FakePickRateLimiter(False)
    assert api.delete().status_code == 204
    assert _rows(world) == []


def test_concurrent_pick_writes_preserve_the_hourly_limit_and_side_effects(world, api, monkeypatch):
    """Require the transactional bound, then prove saturation rejects work.

    The test-only hourly threshold is five, while the shipped default stays
    unchanged. TRACK50-001's earlier overshoot samples remain in the audit;
    TRACK50-013 now requires the configured bound. The barrier is before
    client.put, so a request never waits at it while holding a database lock.
    """
    per_hour = 5
    settings = Settings(
        database_url="postgresql+psycopg://unused",
        _env_file=None,
        cognito_region="ca-central-1",
        cognito_user_pool_id="ca-central-1_concurrency",
        cognito_app_client_id="fixture-client",
        account_lifecycle_enabled=False,
        account_lifecycle_cutover_at=None,
        predictions_enabled=True,
        pick_rate_limit_per_hour=per_hour,
    )
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides.pop(get_pick_rate_limiter, None)
    monkeypatch.setattr("app.users.lifecycle._settings", lambda: settings)
    request_count = 20
    games = [22601000 + index for index in range(request_count + 1)]
    for game in games:
        _schedule(world, game=game)
    db_clock.set_clock(world.engine, EARLY)
    publisher = InMemoryEventPublisher()
    app.dependency_overrides[get_event_bus] = lambda: PostEventBus(publisher)
    barrier = Barrier(request_count)

    def send(game: int) -> int:
        with TestClient(app) as concurrent_client:
            barrier.wait(timeout=15)
            return concurrent_client.put(
                f"/predictions/picks/{game}", json={"side": "home"}
            ).status_code

    with ThreadPoolExecutor(max_workers=request_count) as executor:
        statuses = list(executor.map(send, games[:request_count]))

    accepted_games = {game for game, status in zip(games, statuses) if status == 200}
    accepted = statuses.count(200)
    with world.engine.connect() as connection:
        rows = connection.execute(
            text("SELECT nba_game_id, picked_side FROM picks WHERE user_id = :user_id"),
            {"user_id": world.picker.id},
        ).all()
    print(
        "TRACK50-013 PUT /predictions/picks/{nba_game_id} concurrent result: "
        f"lifecycle=dormant, schema=complete; per-hour={per_hour}; "
        f"requests={request_count}, successful={accepted}, stored={len(rows)}, "
        f"statuses={dict(sorted(Counter(statuses).items()))}"
    )
    assert all(status in (200, 429) for status in statuses), statuses
    assert accepted == per_hour
    assert len(rows) == accepted
    assert {row.nba_game_id for row in rows} == accepted_games
    assert {row.picked_side for row in rows} == {"home"}
    assert publisher.published == []

    refused = api.put(game=games[-1])
    assert refused.status_code == 429
    with world.engine.connect() as connection:
        assert (
            set(
                connection.execute(
                    text("SELECT nba_game_id FROM picks WHERE user_id = :user_id"),
                    {"user_id": world.picker.id},
                ).scalars()
            )
            == accepted_games
        )
    assert publisher.published == []

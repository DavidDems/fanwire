"""PREDICTIONS-004: settlement decisions, the ledger and corrections.

`app.predictions.settlement.run(session, *, recheck_season=None)` against
testcontainers Postgres. The session runs on the fixed-clock engine
(tests/predictions/db_clock.py), so the run's `now()` is the instant the test
sets; fixtures are written with the normal engine. Each test commits the
run's session itself, the way every caller does.

Decisions per game (task.json): a final with the same teams decides won or
lost by the pick's side's score (a tie is void); a final with other teams,
a game absent from game_outcomes, and a game still not final at
lock_at + prediction_void_after_hours (96 by default) are void. The ledger
gets one row per pick whose sum differs from its target. Corrections move
won <-> lost with one row, and a final prediction goes final -> void.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import pytest

from app.db import make_session_factory
from app.dependencies import get_settings
from app.predictions import settlement
from app.predictions.settlement import SettlementResult, UserSettlement
from tests.predictions import db_clock, support

GAME = 22600301
# 2027-01-15 19:30 US Eastern (EST) is 2027-01-16T00:30Z: the lock.
STARTS = datetime(2027, 1, 15, 19, 30)
LOCK = datetime(2027, 1, 16, 0, 30, tzinfo=UTC)
GAME_DATE = date(2027, 1, 15)
CREATED = LOCK - timedelta(days=2)
AFTER = LOCK + timedelta(hours=3)
SEASON = "2026-27"
VOID_AFTER = timedelta(hours=96)
SECOND = timedelta(seconds=1)


def _empty() -> SettlementResult:
    return SettlementResult(
        picks_won=0,
        picks_lost=0,
        picks_voided=0,
        picks_corrected=0,
        ledger_entries=0,
        predictions_final=0,
        predictions_void=0,
        users=(),
    )


def _user(user_id: int, **counts) -> UserSettlement:
    values = {
        "season": SEASON,
        "game_day": GAME_DATE,
        "won": 0,
        "lost": 0,
        "voided": 0,
        "points": 0,
        "voided_nba_game_ids": (),
    }
    values.update(counts)
    return UserSettlement(user_id=user_id, **values)


@pytest.fixture(scope="module")
def db(postgres_url):
    db = support.create_timed_schema(postgres_url)
    yield db
    support.drop_schema(db)


@pytest.fixture()
def world(db, monkeypatch):
    monkeypatch.delenv("PREDICTION_VOID_AFTER_HOURS", raising=False)
    get_settings.cache_clear()
    support.reset(db.engine)
    home, away = support.add_teams(db.engine)
    third = support.add_team(db.engine, 1610612747, "Lakers", "LAL")
    model_id = support.add_model(db.engine, "elo-v1", featured=True)
    yield SimpleNamespace(
        engine=db.engine,
        clock=db.clock,
        home=home,
        away=away,
        third=third,
        model_id=model_id,
        picker=support.add_user(db.engine, "picker"),
        other=support.add_user(db.engine, "other"),
    )
    get_settings.cache_clear()


def _settle(world, at: datetime, **kwargs) -> SettlementResult:
    """One caller's run at `at`: run, then commit."""
    db_clock.set_clock(world.engine, at)
    with make_session_factory(world.clock)() as session:
        result = settlement.run(session, **kwargs)
        session.commit()
    return result


def _schedule(world, game=GAME, starts=STARTS) -> None:
    support.add_scheduled(world.engine, game, starts, home=world.home, away=world.away)


def _final(world, game=GAME, *, home_score=110, away_score=101, home=None, away=None) -> None:
    support.add_result(
        world.engine,
        game,
        STARTS,
        home=home or world.home,
        away=away or world.away,
        home_score=home_score,
        away_score=away_score,
    )


def _pick(
    world,
    *,
    user=None,
    game=GAME,
    side="home",
    points=10,
    season=SEASON,
    game_date=GAME_DATE,
) -> int:
    pick_id = support.add_pick(
        world.engine,
        user_id=(user or world.picker).id,
        nba_game_id=game,
        team_id=world.home if side == "home" else world.away,
        updated_at=CREATED,
        side=side,
        season=season,
        game_date=game_date,
    )
    if points != 10:
        support.set_points(world.engine, pick_id, points)
    return pick_id


def _predict(world, game=GAME) -> int:
    return support.add_prediction(
        world.engine,
        model_id=world.model_id,
        nba_game_id=game,
        home=world.home,
        away=world.away,
        tipoff_at=LOCK,
        home_win_prob="0.6000",
    )


# ------------------------------------------------------------------ won and lost


def test_a_won_pick_is_awarded_its_points_and_the_prediction_goes_final(world):
    _schedule(world)
    _final(world)
    pick = _pick(world, points=14)
    prediction = _predict(world)

    result = _settle(world, AFTER)

    assert result == SettlementResult(
        picks_won=1,
        picks_lost=0,
        picks_voided=0,
        picks_corrected=0,
        ledger_entries=1,
        predictions_final=1,
        predictions_void=0,
        users=(_user(world.picker.id, won=1, points=14),),
    )
    state = support.pick_state(world.engine, pick)
    assert state.status == "won"
    assert state.settled_at == AFTER
    assert state.updated_at == CREATED
    assert support.ledger_of(world.engine, pick) == [
        (world.picker.id, 14, "award", SEASON, GAME_DATE, AFTER)
    ]
    assert support.prediction_state(world.engine, prediction) == ("final", True)


def test_a_lost_pick_writes_no_ledger_row(world):
    _schedule(world)
    _final(world)
    pick = _pick(world, side="away", points=14)

    result = _settle(world, AFTER)

    assert result == SettlementResult(
        picks_won=0,
        picks_lost=1,
        picks_voided=0,
        picks_corrected=0,
        ledger_entries=0,
        predictions_final=0,
        predictions_void=0,
        users=(_user(world.picker.id, lost=1),),
    )
    state = support.pick_state(world.engine, pick)
    assert (state.status, state.settled_at, state.updated_at) == ("lost", AFTER, CREATED)
    assert support.ledger_of(world.engine, pick) == []


@pytest.mark.parametrize(
    ("side", "home_score", "away_score", "status", "home_won"),
    [
        ("home", 110, 101, "won", True),
        ("away", 110, 101, "lost", True),
        ("away", 98, 104, "won", False),
        ("home", 98, 104, "lost", False),
    ],
)
def test_the_side_that_scored_more_wins(world, side, home_score, away_score, status, home_won):
    _schedule(world)
    _final(world, home_score=home_score, away_score=away_score)
    pick = _pick(world, side=side)
    prediction = _predict(world)

    _settle(world, AFTER)

    assert support.pick_state(world.engine, pick).status == status
    assert support.prediction_state(world.engine, prediction) == ("final", home_won)
    expected = [(world.picker.id, 10, "award", SEASON, GAME_DATE, AFTER)] if status == "won" else []
    assert support.ledger_of(world.engine, pick) == expected


# -------------------------------------------------------------------- void causes


def _swapped_teams(world):
    _schedule(world)
    _final(world, home=world.away, away=world.home)


def _other_team_on_the_picked_side(world):
    _schedule(world)
    _final(world, home=world.third, away=world.away)


def _tied_final(world):
    _schedule(world)
    _final(world, home_score=100, away_score=100)


def _absent(world):
    """No scheduled_games row and no games row."""


def _not_final(world):
    _schedule(world)


@pytest.mark.parametrize(
    ("arrange", "at"),
    [
        (_swapped_teams, AFTER),
        (_other_team_on_the_picked_side, AFTER),
        (_tied_final, AFTER),
        (_absent, AFTER),
        (_not_final, LOCK + VOID_AFTER),
    ],
    ids=["swapped-teams", "other-team", "tie", "absent", "not-final-at-lock-plus-96h"],
)
def test_void_causes(world, arrange, at):
    arrange(world)
    pick = _pick(world, points=14)
    prediction = _predict(world)

    result = _settle(world, at)

    assert result == SettlementResult(
        picks_won=0,
        picks_lost=0,
        picks_voided=1,
        picks_corrected=0,
        ledger_entries=0,
        predictions_final=0,
        predictions_void=1,
        users=(_user(world.picker.id, voided=1, voided_nba_game_ids=(GAME,)),),
    )
    state = support.pick_state(world.engine, pick)
    assert (state.status, state.settled_at, state.updated_at) == ("void", at, CREATED)
    assert support.ledger_of(world.engine, pick) == []
    assert support.prediction_state(world.engine, prediction) == ("void", None)


def test_a_scheduled_game_stays_open_one_second_before_lock_plus_96_hours(world):
    _schedule(world)
    pick = _pick(world)
    prediction = _predict(world)

    result = _settle(world, LOCK + VOID_AFTER - SECOND)

    assert result == _empty()
    state = support.pick_state(world.engine, pick)
    assert (state.status, state.settled_at, state.updated_at) == ("open", None, CREATED)
    assert support.prediction_state(world.engine, prediction) == ("open", None)


def test_the_void_window_follows_prediction_void_after_hours(world, monkeypatch):
    monkeypatch.setenv("PREDICTION_VOID_AFTER_HOURS", "48")
    get_settings.cache_clear()
    _schedule(world)
    pick = _pick(world)
    prediction = _predict(world)

    assert _settle(world, LOCK + timedelta(hours=48) - SECOND) == _empty()
    assert support.pick_state(world.engine, pick).status == "open"

    result = _settle(world, LOCK + timedelta(hours=48))

    assert result.picks_voided == 1
    assert result.predictions_void == 1
    assert support.pick_state(world.engine, pick).status == "void"
    assert support.prediction_state(world.engine, prediction) == ("void", None)


def test_a_void_pick_is_never_decided_again(world):
    pick = _pick(world)
    _settle(world, AFTER)
    assert support.pick_state(world.engine, pick).status == "void"

    # The game turns up final afterwards, with the picked side winning.
    _schedule(world)
    _final(world)
    result = _settle(world, AFTER + timedelta(hours=1))

    assert result.users == ()
    assert result.picks_won == 0
    state = support.pick_state(world.engine, pick)
    assert (state.status, state.settled_at) == ("void", AFTER)
    assert support.ledger_of(world.engine, pick) == []


def test_the_void_of_a_won_pick_reverses_its_award(world):
    _schedule(world)
    _final(world)
    pick = _pick(world, points=14)
    prediction = _predict(world)
    _settle(world, AFTER)

    # The stored final now has another team on the picked side.
    support.change_result(world.engine, GAME, home_team_id=world.third)
    later = AFTER + timedelta(hours=1)
    result = _settle(world, later)

    assert result.ledger_entries == 1
    assert result.predictions_void == 1
    assert result.users == (
        _user(world.picker.id, voided=1, points=-14, voided_nba_game_ids=(GAME,)),
    )
    state = support.pick_state(world.engine, pick)
    assert (state.status, state.settled_at, state.updated_at) == ("void", later, CREATED)
    assert support.ledger_of(world.engine, pick) == [
        (world.picker.id, 14, "award", SEASON, GAME_DATE, AFTER),
        (world.picker.id, -14, "reversal", SEASON, GAME_DATE, later),
    ]
    assert support.prediction_state(world.engine, prediction) == ("void", True)


# ------------------------------------------------------------------- idempotence


def test_a_second_run_writes_nothing_and_returns_no_users(world):
    _schedule(world)
    _final(world)
    won = _pick(world, points=12)
    lost = _pick(world, user=world.other, side="away")
    void = _pick(world, game=GAME + 1)
    prediction = _predict(world)
    _settle(world, AFTER)
    ledger = support.ledger_count(world.engine)

    result = _settle(world, AFTER + timedelta(hours=1))

    assert result == _empty()
    assert support.ledger_count(world.engine) == ledger == 1
    for pick, status in ((won, "won"), (lost, "lost"), (void, "void")):
        state = support.pick_state(world.engine, pick)
        assert (state.status, state.settled_at) == (status, AFTER)
    assert support.prediction_state(world.engine, prediction) == ("final", True)


# ------------------------------------------------------------------- corrections


def test_a_correction_moves_won_to_lost_with_one_reversal_and_voids_the_prediction(world):
    _schedule(world)
    _final(world)
    pick = _pick(world, points=14)
    prediction = _predict(world)
    _settle(world, AFTER)

    support.change_result(world.engine, GAME, home_score=98, away_score=104)
    later = AFTER + timedelta(hours=1)
    result = _settle(world, later)

    assert result.picks_corrected == 1
    assert result.ledger_entries == 1
    assert result.predictions_void == 1
    assert result.predictions_final == 0
    assert result.users == (_user(world.picker.id, lost=1, points=-14),)
    state = support.pick_state(world.engine, pick)
    assert (state.status, state.settled_at, state.updated_at) == ("lost", later, CREATED)
    rows = support.ledger_of(world.engine, pick)
    assert rows == [
        (world.picker.id, 14, "award", SEASON, GAME_DATE, AFTER),
        (world.picker.id, -14, "reversal", SEASON, GAME_DATE, later),
    ]
    assert sum(row[1] for row in rows) == 0
    # final -> void with home_won unchanged: the only move the trigger allows.
    assert support.prediction_state(world.engine, prediction) == ("void", True)


def test_a_correction_moves_lost_to_won_with_one_award(world):
    _schedule(world)
    _final(world)
    pick = _pick(world, side="away", points=13)
    _settle(world, AFTER)

    support.change_result(world.engine, GAME, home_score=98, away_score=104)
    later = AFTER + timedelta(hours=1)
    result = _settle(world, later)

    assert result.picks_corrected == 1
    assert result.ledger_entries == 1
    assert result.users == (_user(world.picker.id, won=1, points=13),)
    assert support.pick_state(world.engine, pick).status == "won"
    assert support.ledger_of(world.engine, pick) == [
        (world.picker.id, 13, "award", SEASON, GAME_DATE, later)
    ]


@pytest.mark.parametrize("schedule", [False, True], ids=["now-scheduled", "now-absent"])
def test_a_settled_pick_whose_game_is_no_longer_final_is_left_as_it_is(world, schedule):
    _schedule(world)
    _final(world)
    pick = _pick(world, points=14)
    _settle(world, AFTER)

    support.delete_game_rows(world.engine, GAME, schedule=schedule)
    # Past lock + 96 h, still within the 14-day re-check.
    result = _settle(world, LOCK + timedelta(days=5))

    assert result.users == ()
    assert (result.picks_won, result.picks_lost, result.picks_voided) == (0, 0, 0)
    assert result.picks_corrected == 0
    assert result.ledger_entries == 0
    state = support.pick_state(world.engine, pick)
    assert (state.status, state.settled_at) == ("won", AFTER)
    assert support.ledger_of(world.engine, pick) == [
        (world.picker.id, 14, "award", SEASON, GAME_DATE, AFTER)
    ]


# ------------------------------------------------------------------------- users


def test_a_deactivated_users_pick_still_settles(world):
    gone = support.add_user(world.engine, "gone", deactivated=True)
    _schedule(world)
    _final(world)
    pick = _pick(world, user=gone)

    result = _settle(world, AFTER)

    assert result.users == (_user(gone.id, won=1, points=10),)
    assert support.pick_state(world.engine, pick).status == "won"
    assert support.ledger_of(world.engine, pick) == [
        (gone.id, 10, "award", SEASON, GAME_DATE, AFTER)
    ]


def test_one_user_settlement_per_changed_user(world):
    low, high = GAME + 10, GAME + 20
    waiting = support.add_user(world.engine, "waiting")
    _schedule(world)
    _final(world)
    _schedule(world, game=GAME + 30, starts=datetime(2027, 1, 20, 19, 30))
    _pick(world, points=12)  # won
    _pick(world, game=high, season="2025-26")  # absent: void, an older season
    _pick(world, game=low)  # absent: void
    _pick(world, user=world.other, side="away")  # lost
    _pick(world, user=waiting, game=GAME + 30)  # before its lock: unchanged

    result = _settle(world, AFTER)

    assert (result.picks_won, result.picks_lost, result.picks_voided) == (1, 1, 2)
    assert result.ledger_entries == 1
    assert sorted(result.users, key=lambda u: u.user_id) == sorted(
        [
            _user(world.picker.id, won=1, voided=2, points=12, voided_nba_game_ids=(low, high)),
            _user(world.other.id, lost=1),
        ],
        key=lambda u: u.user_id,
    )


def test_a_user_with_picks_on_two_days_gets_one_settlement_per_day(world):
    next_game = GAME + 1
    next_day = GAME_DATE + timedelta(days=1)
    _schedule(world)
    _final(world)
    _schedule(world, game=next_game, starts=STARTS + timedelta(days=1))
    _final(world, game=next_game)
    _pick(world, points=12)  # won, on GAME_DATE
    _pick(world, game=next_game, side="away", game_date=next_day)  # lost, the next day

    result = _settle(world, AFTER + timedelta(days=1))

    assert result.users == (
        _user(world.picker.id, won=1, points=12),
        _user(world.picker.id, game_day=next_day, lost=1),
    )


# ------------------------------------------------------------------------- scope


def test_an_open_pick_is_settled_however_old_its_game(world):
    _schedule(world)
    _final(world)
    pick = _pick(world)

    _settle(world, LOCK + timedelta(days=40))

    assert support.pick_state(world.engine, pick).status == "won"


def _settled_then_corrected(world) -> tuple[int, int]:
    """A pick won and a prediction final at AFTER; then the stored final is
    corrected so the away side won."""
    _schedule(world)
    _final(world)
    pick = _pick(world)
    prediction = _predict(world)
    _settle(world, AFTER)
    support.change_result(world.engine, GAME, home_score=98, away_score=104)
    return pick, prediction


# The game's US Eastern date is 2027-01-15. Each clock is 22:00 Eastern on
# the date named, already the next day in UTC, so a UTC date would be off by
# one: "the last 14 days" is game_date >= (Eastern date of now()) - 14 days.
@pytest.mark.parametrize(
    ("at", "rechecked"),
    [
        (datetime(2027, 1, 29, 3, 0, tzinfo=UTC), True),  # 2027-01-28 ET: 13 days
        (datetime(2027, 1, 30, 3, 0, tzinfo=UTC), True),  # 2027-01-29 ET: 14 days
        (datetime(2027, 1, 31, 3, 0, tzinfo=UTC), False),  # 2027-01-30 ET: 15 days
    ],
    ids=["13-days", "14-days", "15-days"],
)
def test_settled_picks_are_rechecked_for_14_days_eastern(world, at, rechecked):
    pick, prediction = _settled_then_corrected(world)

    result = _settle(world, at)

    if rechecked:
        assert support.pick_state(world.engine, pick).status == "lost"
        assert support.prediction_state(world.engine, prediction) == ("void", True)
        assert result.users == (_user(world.picker.id, lost=1, points=-10),)
    else:
        assert result.users == ()
        assert support.pick_state(world.engine, pick).status == "won"
        assert support.prediction_state(world.engine, prediction) == ("final", True)
        assert len(support.ledger_of(world.engine, pick)) == 1


def test_recheck_season_re_examines_an_older_pick(world):
    pick, prediction = _settled_then_corrected(world)
    long_after = LOCK + timedelta(days=60)

    assert _settle(world, long_after) == _empty()
    assert _settle(world, long_after, recheck_season="2025-26") == _empty()
    assert support.pick_state(world.engine, pick).status == "won"

    result = _settle(world, long_after, recheck_season=SEASON)

    assert result.picks_corrected == 1
    assert result.users == (_user(world.picker.id, lost=1, points=-10),)
    assert support.pick_state(world.engine, pick).status == "lost"
    assert support.prediction_state(world.engine, prediction) == ("void", True)
    assert [row[1] for row in support.ledger_of(world.engine, pick)] == [10, -10]

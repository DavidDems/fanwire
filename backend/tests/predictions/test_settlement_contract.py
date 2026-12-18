"""PREDICTIONS-004: settlement's result types, constants, setting and publish.

Pure unit tests, no database. `settlement.publish(result, bus)` sends one
PicksSettled per UserSettlement with detail exactly {user_id, season, won,
lost, voided, points, voided_nba_game_ids} (PostEventBus adds published_at);
a publish error is logged with the event name and exception type only,
counted, and never raised; it returns the number published.
"""

from __future__ import annotations

import json
import logging
from dataclasses import FrozenInstanceError, fields
from datetime import date

import pytest

from app.eventbus import EventPublisher, InMemoryEventPublisher, PostEventBus
from app.predictions import settlement
from app.predictions.settlement import PICKS_SETTLED, SettlementResult, UserSettlement
from app.settings import Settings

_DETAIL_KEYS = {
    "user_id",
    "season",
    "game_day",
    "won",
    "lost",
    "voided",
    "points",
    "voided_nba_game_ids",
}
_SECRET = "diagnostic-that-must-not-be-logged"


def _settings(**values) -> Settings:
    return Settings(database_url="postgresql+psycopg://unused", _env_file=None, **values)


def _result(*users: UserSettlement) -> SettlementResult:
    return SettlementResult(
        picks_won=1,
        picks_lost=1,
        picks_voided=2,
        picks_corrected=0,
        ledger_entries=1,
        predictions_final=1,
        predictions_void=1,
        users=users,
    )


ALICE = UserSettlement(
    user_id=7,
    season="2026-27",
    game_day=date(2027, 1, 15),
    won=1,
    lost=0,
    voided=2,
    points=12,
    voided_nba_game_ids=(22600110, 22600120),
)
BOB = UserSettlement(
    user_id=9,
    season="2026-27",
    game_day=date(2027, 1, 16),
    won=0,
    lost=1,
    voided=0,
    points=0,
    voided_nba_game_ids=(),
)


def test_constants():
    assert PICKS_SETTLED == "PicksSettled"
    assert settlement.RECHECK_DAYS == 14


def test_user_settlement_has_exactly_its_fields_and_is_frozen():
    assert {f.name for f in fields(UserSettlement)} == _DETAIL_KEYS
    assert len(fields(UserSettlement)) == len(_DETAIL_KEYS)
    with pytest.raises(FrozenInstanceError):
        ALICE.won = 2  # type: ignore[misc]


def test_settlement_result_has_exactly_its_fields_and_is_frozen():
    assert {f.name for f in fields(SettlementResult)} == {
        "picks_won",
        "picks_lost",
        "picks_voided",
        "picks_corrected",
        "ledger_entries",
        "predictions_final",
        "predictions_void",
        "users",
    }
    assert len(fields(SettlementResult)) == 8
    result = _result(ALICE)
    with pytest.raises(FrozenInstanceError):
        result.picks_won = 2  # type: ignore[misc]


def test_the_void_window_defaults_to_96_hours(monkeypatch):
    monkeypatch.delenv("PREDICTION_VOID_AFTER_HOURS", raising=False)
    assert _settings().prediction_void_after_hours == 96


def test_the_void_window_reads_its_environment_variable(monkeypatch):
    monkeypatch.setenv("PREDICTION_VOID_AFTER_HOURS", "48")
    assert _settings().prediction_void_after_hours == 48


def test_publish_sends_one_picks_settled_per_user_with_the_exact_detail():
    publisher = InMemoryEventPublisher()

    assert settlement.publish(_result(ALICE, BOB), PostEventBus(publisher)) == 2

    assert [event.name for event in publisher.published] == [PICKS_SETTLED, PICKS_SETTLED]
    details = sorted(publisher.published, key=lambda event: event.detail["user_id"])
    for event in details:
        assert set(event.detail) == _DETAIL_KEYS | {"published_at"}
    assert {k: details[0].detail[k] for k in _DETAIL_KEYS} == {
        "user_id": 7,
        "season": "2026-27",
        "game_day": "2027-01-15",
        "won": 1,
        "lost": 0,
        "voided": 2,
        "points": 12,
        "voided_nba_game_ids": [22600110, 22600120],
    }
    assert {k: details[1].detail[k] for k in _DETAIL_KEYS} == {
        "user_id": 9,
        "season": "2026-27",
        "game_day": "2027-01-16",
        "won": 0,
        "lost": 1,
        "voided": 0,
        "points": 0,
        "voided_nba_game_ids": [],
    }


def test_publish_with_no_users_publishes_nothing():
    publisher = InMemoryEventPublisher()
    assert settlement.publish(_result(), PostEventBus(publisher)) == 0
    assert publisher.published == []


class _FailsFor(EventPublisher):
    """Raises for the event of one user; records the others."""

    def __init__(self, user_id: int) -> None:
        self.user_id = user_id
        self.inner = InMemoryEventPublisher()

    def put_event(self, *, source: str, detail_type: str, detail: str) -> None:
        if json.loads(detail)["user_id"] == self.user_id:
            raise ConnectionError(_SECRET)
        self.inner.put_event(source=source, detail_type=detail_type, detail=detail)


@pytest.mark.parametrize("failing", [ALICE.user_id, BOB.user_id])
def test_a_publish_error_is_logged_and_counted_never_raised(caplog, monkeypatch, failing):
    # alembic/env.py's fileConfig disables every existing logger, and a
    # migration test earlier in the same process runs it.
    monkeypatch.setattr(settlement.logger, "disabled", False)
    caplog.set_level(logging.DEBUG)
    publisher = _FailsFor(failing)

    assert settlement.publish(_result(ALICE, BOB), PostEventBus(publisher)) == 1

    assert [event.detail["user_id"] for event in publisher.inner.published] == [
        uid for uid in (ALICE.user_id, BOB.user_id) if uid != failing
    ]
    assert PICKS_SETTLED in caplog.text
    assert "ConnectionError" in caplog.text
    assert _SECRET not in caplog.text

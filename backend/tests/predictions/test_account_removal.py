"""PREDICTIONS-002: account deletion removes the account's picks and points (ADR 0046 item 4).

app.predictions.service.remove_account_predictions(session, user_id) deletes
the user's points_ledger rows, then their picks, and does not commit:
lifecycle.remove_local_data owns the transaction. app.account_deletion._cleanup
calls it after remove_account_posts and before remove_account_user, whose
user-row delete those rows' foreign keys would otherwise block.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app import account_deletion
from app.db import Base, make_engine, make_session_factory
from app.events.models import Team
from app.predictions import models, service
from app.users.models import User
from tests.clear_tables import clear_tables


def _seed_predictions(factory, owner_id: int, other_id: int) -> dict:
    """A model prediction, the owner's two picks with ledger rows, and one pick of another user."""
    with factory() as session:
        home = Team(
            nba_team_id=1610612738,
            name="Celtics",
            abbreviation="BOS",
            conference="East",
            division="Atlantic",
        )
        away = Team(
            nba_team_id=1610612752,
            name="Knicks",
            abbreviation="NYK",
            conference="East",
            division="Atlantic",
        )
        model = models.ModelVersion(
            key="elo-v1", name="Elo", description="Elo ratings", code_ref="abc123", status="live"
        )
        session.add_all([home, away, model])
        session.flush()
        prediction = models.ModelPrediction(
            model_id=model.id,
            nba_game_id=22600001,
            season="2026-27",
            home_team_id=home.id,
            away_team_id=away.id,
            tipoff_at=datetime(2026, 11, 1, 0, 30, tzinfo=UTC),
            home_win_prob=Decimal("0.6100"),
            expected_margin=Decimal("3.5"),
            status="final",
            home_won=True,
        )
        session.add(prediction)
        session.flush()

        def pick(user_id: int, nba_game_id: int, **extra) -> models.Pick:
            return models.Pick(
                user_id=user_id,
                nba_game_id=nba_game_id,
                season="2026-27",
                game_date=date(2026, 10, 31),
                picked_side="home",
                picked_team_id=home.id,
                points_if_correct=14,
                status="won",
                **extra,
            )

        owned = [
            pick(owner_id, 22600001, model_prediction_id=prediction.id, model_prob=Decimal("0.61")),
            pick(owner_id, 22600002),
        ]
        others = pick(
            other_id, 22600001, model_prediction_id=prediction.id, model_prob=Decimal("0.61")
        )
        session.add_all([*owned, others])
        session.flush()

        def ledger(user_id: int, pick_id: int, kind: str, delta: int) -> models.LedgerEntry:
            return models.LedgerEntry(
                user_id=user_id,
                pick_id=pick_id,
                delta=delta,
                kind=kind,
                season="2026-27",
                game_date=date(2026, 10, 31),
            )

        session.add_all(
            [
                ledger(owner_id, owned[0].id, "award", 14),
                ledger(owner_id, owned[1].id, "award", 14),
                ledger(owner_id, owned[1].id, "reversal", -14),
                ledger(other_id, others.id, "award", 14),
            ]
        )
        session.commit()
        return {"prediction": prediction.id, "other_pick": others.id}


def _count(session, model, user_id: int | None = None) -> int:
    query = select(func.count()).select_from(model)
    if user_id is not None:
        query = query.where(model.user_id == user_id)
    return session.scalar(query)


# --------------------------------------------------------- the service function


@pytest.fixture()
def factory(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield make_session_factory(engine)
    clear_tables(engine)
    engine.dispose()


@pytest.fixture()
def accounts(factory):
    with factory() as session:
        owner = User(cognito_sub="sub-owner", username="owner", date_of_birth=date(1990, 1, 1))
        other = User(cognito_sub="sub-other", username="other", date_of_birth=date(1990, 1, 1))
        session.add_all([owner, other])
        session.commit()
        owner_id, other_id = owner.id, other.id
    seeded = _seed_predictions(factory, owner_id, other_id)
    return {"owner": owner_id, "other": other_id, **seeded}


def test_it_removes_the_accounts_picks_and_ledger_rows_and_keeps_others(factory, accounts):
    with factory() as session:
        service.remove_account_predictions(session, accounts["owner"])
        session.commit()

    with factory() as session:
        assert _count(session, models.LedgerEntry, accounts["owner"]) == 0
        assert _count(session, models.Pick, accounts["owner"]) == 0
        assert _count(session, models.LedgerEntry, accounts["other"]) == 1
        assert _count(session, models.Pick, accounts["other"]) == 1
        assert session.get(models.Pick, accounts["other_pick"]) is not None


def test_it_does_not_commit(factory, accounts):
    with factory() as session:
        service.remove_account_predictions(session, accounts["owner"])
        session.rollback()

    with factory() as session:
        assert _count(session, models.Pick, accounts["owner"]) == 2
        assert _count(session, models.LedgerEntry, accounts["owner"]) == 3


def test_a_rerun_is_a_no_op(factory, accounts):
    for _ in range(2):
        with factory() as session:
            service.remove_account_predictions(session, accounts["owner"])
            session.commit()

    with factory() as session:
        assert _count(session, models.Pick) == 1
        assert _count(session, models.LedgerEntry) == 1


def test_model_predictions_are_untouched(factory, accounts):
    with factory() as session:
        service.remove_account_predictions(session, accounts["owner"])
        session.commit()

    with factory() as session:
        prediction = session.get(models.ModelPrediction, accounts["prediction"])
        assert prediction is not None
        assert (prediction.status, prediction.home_won) == ("final", True)
        assert _count(session, models.ModelPrediction) == 1


# ---------------------------------------------------------- account deletion


def test_cleanup_removes_predictions_after_posts_and_before_the_user(monkeypatch):
    calls: list[str] = []
    for name in (
        "clear_account_picture",
        "remove_account_notifications",
        "remove_account_media",
        "remove_account_posts",
        "remove_account_predictions",
        "remove_account_user",
    ):
        monkeypatch.setattr(
            account_deletion, name, lambda *args, _name=name, **kwargs: calls.append(_name)
        )

    account_deletion._cleanup(object(), 7, [1, 2])

    assert calls == [
        "clear_account_picture",
        "remove_account_notifications",
        "remove_account_media",
        "remove_account_posts",
        "remove_account_predictions",
        "remove_account_user",
    ]


def test_cleanup_hands_the_session_and_user_id_to_remove_account_predictions(monkeypatch):
    seen = []
    for name in (
        "clear_account_picture",
        "remove_account_notifications",
        "remove_account_media",
        "remove_account_posts",
        "remove_account_user",
    ):
        monkeypatch.setattr(account_deletion, name, lambda *args, **kwargs: None)
    monkeypatch.setattr(
        account_deletion,
        "remove_account_predictions",
        lambda session, user_id: seen.append((session, user_id)),
    )
    session = object()

    account_deletion._cleanup(session, 7, [1, 2])

    assert seen == [(session, 7)]


def test_deleting_an_account_with_picks_and_points_completes(lifecycle_case):
    case = lifecycle_case
    owner = case.seed("picker", with_media=False)
    other = case.seed("bystander", with_media=False)
    seeded = _seed_predictions(case.factory, owner.user_id, other.user_id)

    case.delete(owner.sub)

    assert case.operation(owner.sub).status == "completed"
    with case.factory() as session:
        assert session.get(User, owner.user_id) is None
        assert _count(session, models.Pick, owner.user_id) == 0
        assert _count(session, models.LedgerEntry, owner.user_id) == 0
        assert _count(session, models.Pick, other.user_id) == 1
        assert _count(session, models.LedgerEntry, other.user_id) == 1
        assert session.get(models.ModelPrediction, seeded["prediction"]) is not None

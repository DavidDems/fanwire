"""Shared fixtures-as-functions for the PREDICTIONS-003 Postgres tests.

Every row is written with the normal engine (never the clock engine: see
tests/predictions/db_clock.py). Tests may use app.events.models and
app.users.models directly; only app/predictions/ may not.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace

from sqlalchemy import Engine, text

from app.db import Base, make_engine, make_session_factory
from app.events.models import Game, ScheduledGame, Team
from app.predictions import models
from app.users.models import User
from tests.predictions import db_clock

_TABLES = (
    "points_ledger, picks, model_predictions, team_ratings, prediction_backtests, "
    "prediction_models, games, scheduled_games, users, teams"
)


def create_schema(postgres_url: str) -> SimpleNamespace:
    """create_all on a normal engine, the fixed clock, and the clock engine."""
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    db_clock.install(engine)
    clock = db_clock.clock_engine(postgres_url)
    return SimpleNamespace(engine=engine, clock=clock)


def drop_schema(db: SimpleNamespace) -> None:
    db.clock.dispose()
    db.engine.dispose()


def reset(engine: Engine) -> None:
    """Empty every table the tests touch. TRUNCATE fires no row trigger."""
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {_TABLES} RESTART IDENTITY CASCADE"))


def add_teams(engine: Engine) -> tuple[int, int]:
    """Two teams; returns (home id, away id)."""
    with make_session_factory(engine)() as session:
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
        session.add_all([home, away])
        session.commit()
        return home.id, away.id


def add_user(engine: Engine, username: str, *, deactivated: bool = False) -> User:
    """A committed, detached User (expire_on_commit is off)."""
    with make_session_factory(engine)() as session:
        user = User(
            cognito_sub=f"sub-{username}",
            username=username,
            date_of_birth=date(1990, 1, 1),
            deleted_at=datetime(2026, 1, 2, tzinfo=UTC) if deactivated else None,
        )
        session.add(user)
        session.commit()
        return user


def add_scheduled(
    engine: Engine,
    nba_game_id: int,
    starts: datetime,
    *,
    home: int | None,
    away: int | None,
    season: str = "2026-27",
    time_tbd: bool = False,
) -> None:
    """A scheduled_games row; `starts` is naive US Eastern (00:00 when TBD)."""
    with make_session_factory(engine)() as session:
        session.add(
            ScheduledGame(
                nba_game_id=nba_game_id,
                season=season,
                date=starts,
                time_tbd=time_tbd,
                game_type="regular",
                home_team_id=home,
                away_team_id=away,
            )
        )
        session.commit()


def move_scheduled(engine: Engine, nba_game_id: int, starts: datetime) -> None:
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE scheduled_games SET date = :d WHERE nba_game_id = :g"),
            {"d": starts, "g": nba_game_id},
        )


def add_final(engine: Engine, nba_game_id: int, played: datetime, *, home: int, away: int) -> None:
    """A completed games row; `played` is naive US Eastern."""
    with make_session_factory(engine)() as session:
        session.add(
            Game(
                nba_game_id=nba_game_id,
                home_team_id=home,
                away_team_id=away,
                date=played,
                season="2026-27",
                home_score=110,
                away_score=101,
                game_type="regular",
            )
        )
        session.commit()


def add_model(engine: Engine, key: str = "elo-v1", *, featured: bool = True) -> int:
    with make_session_factory(engine)() as session:
        model = models.ModelVersion(
            key=key,
            name=key,
            description=f"{key} ratings",
            code_ref="abc123",
            status="live",
            featured=featured,
        )
        session.add(model)
        session.commit()
        return model.id


def add_prediction(
    engine: Engine,
    *,
    model_id: int,
    nba_game_id: int,
    home: int,
    away: int,
    tipoff_at: datetime,
    home_win_prob: str,
    status: str = "open",
) -> int:
    with make_session_factory(engine)() as session:
        prediction = models.ModelPrediction(
            model_id=model_id,
            nba_game_id=nba_game_id,
            season="2026-27",
            home_team_id=home,
            away_team_id=away,
            tipoff_at=tipoff_at,
            home_win_prob=Decimal(home_win_prob),
            expected_margin=Decimal("2.5"),
            status=status,
        )
        session.add(prediction)
        session.commit()
        return prediction.id


def add_pick(
    engine: Engine,
    *,
    user_id: int,
    nba_game_id: int,
    team_id: int,
    updated_at: datetime,
    status: str = "open",
    side: str = "home",
    created_at: datetime | None = None,
    settled_at: datetime | None = None,
    season: str = "2026-27",
    game_date: date = date(2027, 1, 15),
) -> int:
    """A picks row with explicit timestamps (no model prediction, 10 points)."""
    with make_session_factory(engine)() as session:
        pick = models.Pick(
            user_id=user_id,
            nba_game_id=nba_game_id,
            season=season,
            game_date=game_date,
            picked_side=side,
            picked_team_id=team_id,
            points_if_correct=10,
            status=status,
            created_at=created_at or updated_at,
            updated_at=updated_at,
            settled_at=settled_at,
        )
        session.add(pick)
        session.commit()
        return pick.id


def picks_of(engine: Engine, user_id: int, nba_game_id: int) -> list:
    """Every picks row of one user and game, by id."""
    with engine.connect() as conn:
        return list(
            conn.execute(
                text("SELECT * FROM picks WHERE user_id = :u AND nba_game_id = :g ORDER BY id"),
                {"u": user_id, "g": nba_game_id},
            ).all()
        )

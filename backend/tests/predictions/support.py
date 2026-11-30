"""Shared fixtures-as-functions for the PREDICTIONS-003 Postgres tests.

Every row is written with the normal engine (never the clock engine: see
tests/predictions/db_clock.py). Tests may use app.events.models and
app.users.models directly; only app/predictions/ may not.
"""

from __future__ import annotations

import itertools
from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace

import sqlalchemy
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


# PREDICTIONS-004 (settlement) additions.


def add_team(engine: Engine, nba_team_id: int, name: str, abbreviation: str) -> int:
    """One more team; returns its id."""
    with make_session_factory(engine)() as session:
        team = Team(
            nba_team_id=nba_team_id,
            name=name,
            abbreviation=abbreviation,
            conference="West",
            division="Pacific",
        )
        session.add(team)
        session.commit()
        return team.id


def add_result(
    engine: Engine,
    nba_game_id: int,
    played: datetime,
    *,
    home: int,
    away: int,
    home_score: int,
    away_score: int,
    season: str = "2026-27",
) -> None:
    """A games row with the given score; `played` is naive US Eastern."""
    with make_session_factory(engine)() as session:
        session.add(
            Game(
                nba_game_id=nba_game_id,
                home_team_id=home,
                away_team_id=away,
                date=played,
                season=season,
                home_score=home_score,
                away_score=away_score,
                game_type="regular",
            )
        )
        session.commit()


def change_result(engine: Engine, nba_game_id: int, **columns: int) -> None:
    """Correct a stored games row in place (home_team_id, away_team_id,
    home_score, away_score)."""
    allowed = {"home_team_id", "away_team_id", "home_score", "away_score"}
    if not columns or set(columns) - allowed:
        raise ValueError(f"change_result takes only {sorted(allowed)}")
    assignments = ", ".join(f"{name} = :{name}" for name in sorted(columns))
    with engine.begin() as conn:
        conn.execute(
            text(f"UPDATE games SET {assignments} WHERE nba_game_id = :g"),
            {**columns, "g": nba_game_id},
        )


def delete_game_rows(engine: Engine, nba_game_id: int, *, schedule: bool) -> None:
    """Delete the games row, and the scheduled_games row too when `schedule`."""
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM games WHERE nba_game_id = :g"), {"g": nba_game_id})
        if schedule:
            conn.execute(
                text("DELETE FROM scheduled_games WHERE nba_game_id = :g"), {"g": nba_game_id}
            )


def pick_state(engine: Engine, pick_id: int) -> SimpleNamespace:
    """A pick's status, settled_at and updated_at, read on a fresh connection."""
    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT status, settled_at, updated_at FROM picks WHERE id = :id"), {"id": pick_id}
        ).one()
    return SimpleNamespace(status=row.status, settled_at=row.settled_at, updated_at=row.updated_at)


def prediction_state(engine: Engine, prediction_id: int) -> tuple[str, bool | None]:
    """A model prediction's (status, home_won)."""
    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT status, home_won FROM model_predictions WHERE id = :id"),
            {"id": prediction_id},
        ).one()
    return row.status, row.home_won


def ledger_of(engine: Engine, pick_id: int) -> list[tuple]:
    """A pick's ledger rows, oldest first, as (user_id, delta, kind, season,
    game_date, created_at)."""
    with engine.connect() as conn:
        return [
            tuple(row)
            for row in conn.execute(
                text(
                    "SELECT user_id, delta, kind, season, game_date, created_at "
                    "FROM points_ledger WHERE pick_id = :p ORDER BY id"
                ),
                {"p": pick_id},
            )
        ]


def ledger_count(engine: Engine) -> int:
    with engine.connect() as conn:
        return conn.execute(text("SELECT count(*) FROM points_ledger")).scalar_one()


def set_points(engine: Engine, pick_id: int, points: int) -> None:
    """Change a pick's points_if_correct (add_pick writes 10)."""
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE picks SET points_if_correct = :p WHERE id = :id"),
            {"p": points, "id": pick_id},
        )


#: Every connection the settlement tests open fails fast instead of hanging
#: when it contends for an advisory lock or a FOR UPDATE row.
TIMEOUT_OPTIONS = "-c lock_timeout=5s -c statement_timeout=30s"


def create_timed_schema(postgres_url: str) -> SimpleNamespace:
    """create_schema's engines, each connection with TIMEOUT_OPTIONS set."""
    engine = sqlalchemy.create_engine(
        postgres_url, pool_pre_ping=True, connect_args={"options": TIMEOUT_OPTIONS}
    )
    Base.metadata.create_all(engine)
    db_clock.install(engine)
    clock = sqlalchemy.create_engine(
        postgres_url,
        connect_args={"options": f"-c search_path={db_clock._SEARCH_PATH} {TIMEOUT_OPTIONS}"},
    )
    return SimpleNamespace(engine=engine, clock=clock)


# PREDICTIONS-005 (reads and boards) additions.

#: Synthetic nba_game_ids for board picks, unique per process so one user
#: never holds two live picks on one game across calls.
_BOARD_GAMES = itertools.count(40_000_001)


def add_member(
    engine: Engine, username: str, *, verified: bool = True, deactivated: bool = False
) -> User:
    """add_user, then email_verified set as asked (the column defaults to
    false). The returned User is detached; its email_verified is not read."""
    user = add_user(engine, username, deactivated=deactivated)
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE users SET email_verified = :v WHERE id = :id"),
            {"v": verified, "id": user.id},
        )
    return user


def follow(engine: Engine, follower_id: int, *followed_ids: int) -> None:
    """follows rows from `follower_id` to each of `followed_ids`."""
    with engine.begin() as conn:
        for followed in followed_ids:
            conn.execute(
                text("INSERT INTO follows (follower_user_id, followed_user_id) VALUES (:a, :b)"),
                {"a": follower_id, "b": followed},
            )


_ADD_SETTLED = text(
    "INSERT INTO picks (user_id, nba_game_id, season, game_date, picked_side, picked_team_id, "
    "model_prediction_id, model_prob, points_if_correct, status, created_at, updated_at, "
    "settled_at) "
    "SELECT :user_id, CAST(:first AS bigint) + g, :season, :game_date, 'home', :team_id, "
    "CAST(:prediction_id AS bigint), CAST(:model_prob AS numeric(5,4)), :points, :status, "
    ":at, :at, CASE WHEN :status = 'open' THEN NULL ELSE CAST(:at AS timestamptz) END "
    "FROM generate_series(0, :n - 1) AS g ORDER BY g RETURNING id"
)
_AWARD = text(
    "INSERT INTO points_ledger (user_id, pick_id, delta, kind, season, game_date) "
    "SELECT user_id, id, points_if_correct, 'award', season, game_date FROM picks "
    "WHERE id = ANY(CAST(:ids AS bigint[]))"
)


def add_picks(
    engine: Engine,
    *,
    user_id: int,
    team_id: int,
    status: str,
    n: int,
    points: int = 10,
    model_prob: str | None = None,
    prediction_id: int | None = None,
    season: str = "2026-27",
    game_date: date = date(2027, 1, 15),
) -> list[int]:
    """`n` picks of one status in one statement, each on its own synthetic
    game; a won pick gets its award ledger row (points_if_correct = `points`,
    10..20). A model_prob needs a prediction_id (ck_picks_model_prob).
    Returns the pick ids, ascending."""
    if n <= 0:
        return []
    if (model_prob is None) != (prediction_id is None):
        raise ValueError("model_prob and prediction_id go together")
    first = next(_BOARD_GAMES)
    for _ in range(n - 1):
        next(_BOARD_GAMES)
    with engine.begin() as conn:
        ids = list(
            conn.execute(
                _ADD_SETTLED,
                {
                    "user_id": user_id,
                    "first": first,
                    "season": season,
                    "game_date": game_date,
                    "team_id": team_id,
                    "prediction_id": prediction_id,
                    "model_prob": None if model_prob is None else Decimal(model_prob),
                    "points": points,
                    "status": status,
                    "at": datetime(2026, 10, 1, tzinfo=UTC),
                    "n": n,
                },
            ).scalars()
        )
        if status == "won":
            conn.execute(_AWARD, {"ids": ids})
    return ids


def add_record(
    engine: Engine,
    *,
    user_id: int,
    team_id: int,
    won: int = 0,
    lost: int = 0,
    void: int = 0,
    open_: int = 0,
    points: int = 10,
    **kwargs,
) -> None:
    """A user's picks by status in one period (add_picks' keyword arguments:
    season, game_date, model_prob, prediction_id). Each won pick is worth
    `points` in the ledger."""
    for status, n in (("won", won), ("lost", lost), ("void", void), ("open", open_)):
        add_picks(
            engine, user_id=user_id, team_id=team_id, status=status, n=n, points=points, **kwargs
        )


def add_ledger(engine: Engine, pick_id: int, delta: int) -> None:
    """One more ledger row on a pick (its user, season and game_date): an
    award when `delta` is positive, a reversal when negative."""
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO points_ledger (user_id, pick_id, delta, kind, season, game_date) "
                "SELECT user_id, id, :d, CASE WHEN :d > 0 THEN 'award' ELSE 'reversal' END, "
                "season, game_date FROM picks WHERE id = :p"
            ),
            {"d": delta, "p": pick_id},
        )


def set_status(engine: Engine, pick_id: int, status: str) -> None:
    with engine.begin() as conn:
        conn.execute(
            text("UPDATE picks SET status = :s WHERE id = :id"), {"s": status, "id": pick_id}
        )

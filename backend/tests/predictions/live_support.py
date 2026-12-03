"""PREDICTIONS-009 test helpers: the elo-mov-1 row, US Eastern wall times,
the replay the stored rows must match, and table snapshots.

The tests build the schema with `Base.metadata.create_all`, not migrations,
so `add_elo` writes the `prediction_models` row the migration would, with the
same values (task.json). Every row is written with the normal engine, never
the clock engine (tests/predictions/db_clock.py).
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import Engine, text

from app.db import make_session_factory
from app.events.service import final_games
from app.predictions import models
from app.predictions.backtest import REPLAY_FROM_SEASON
from app.predictions.forecasting.elo import EloMov1

EASTERN = ZoneInfo("America/New_York")

ELO_KEY = "elo-mov-1"
ELO_NAME = "Elo with margin of victory"
ELO_DESCRIPTION = "Team ratings from past results only: no player or injury data."
ELO_CODE_REF = "app.predictions.forecasting.elo.EloMov1"

#: The fields every ForecastRunReport carries (task.json).
REPORT_FIELDS = (
    "model_key",
    "games_replayed",
    "ratings_written",
    "ratings_rewritten",
    "backtest_stored",
    "inserted",
    "refreshed",
    "unchanged",
    "skipped_locked",
)

#: Half a unit of team_ratings' numeric(7,2): the stored value is the
#: replay's float rounded to the column's scale.
RATING_TOLERANCE = Decimal("0.005")


def add_elo(
    engine: Engine,
    *,
    key: str = ELO_KEY,
    status: str = "live",
    featured: bool = True,
) -> int:
    """The prediction_models row the migration writes (key, status and
    featured overridable); returns its id."""
    with make_session_factory(engine)() as session:
        model = models.ModelVersion(
            key=key,
            name=ELO_NAME,
            description=ELO_DESCRIPTION,
            params=EloMov1().params(),
            code_ref=ELO_CODE_REF,
            status=status,
            featured=featured,
        )
        session.add(model)
        session.commit()
        return model.id


def eastern(instant: datetime) -> datetime:
    """An aware instant as the naive US Eastern wall time scheduled_games and
    games store."""
    if instant.tzinfo is None:
        raise ValueError("expected an aware datetime")
    return instant.astimezone(EASTERN).replace(tzinfo=None)


def instant(naive_eastern: datetime) -> datetime:
    """A naive US Eastern wall time as an aware UTC instant."""
    return naive_eastern.replace(tzinfo=EASTERN, fold=0).astimezone(UTC)


def report_fields(report: Any) -> dict[str, Any]:
    return {name: getattr(report, name) for name in REPORT_FIELDS}


def quantize(value: float, places: str) -> set[Decimal]:
    """`value` rounded ROUND_HALF_UP to `places` ("0.0001"), from both its
    exact binary value and its shortest repr (they differ only on a tie)."""
    step = Decimal(places)
    return {
        Decimal(value).quantize(step, rounding=ROUND_HALF_UP),
        Decimal(repr(value)).quantize(step, rounding=ROUND_HALF_UP),
    }


def json_safe(mapping: Any) -> Any:
    """`mapping` as it reads back from a jsonb column."""
    return json.loads(json.dumps(dict(mapping)))


def fresh_replay(engine: Engine) -> dict[tuple[int, int], tuple]:
    """A fresh replay of every stored final game, as the team_ratings rows it
    implies: (nba_game_id, team_id) -> (game_date, season, rating_before,
    rating_after), ratings as the replay's floats."""
    with make_session_factory(engine)() as session:
        games = final_games(session, REPLAY_FROM_SEASON)
    dates = {game.nba_game_id: game.date.date() for game in games}
    expected: dict[tuple[int, int], tuple] = {}
    for rated in EloMov1().replay(games).games:
        game_date = dates[rated.nba_game_id]
        expected[(rated.nba_game_id, rated.home_team_id)] = (
            game_date,
            rated.season,
            rated.home_before,
            rated.home_after,
        )
        expected[(rated.nba_game_id, rated.away_team_id)] = (
            game_date,
            rated.season,
            rated.away_before,
            rated.away_after,
        )
    return expected


def stored_ratings(engine: Engine, model_id: int) -> dict[tuple[int, int], Any]:
    """The model's team_ratings rows by (nba_game_id, team_id)."""
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT xmin::text AS row_version, * FROM team_ratings WHERE model_id = :m"),
            {"m": model_id},
        ).all()
    return {(row.nba_game_id, row.team_id): row for row in rows}


def assert_ratings_match_replay(engine: Engine, model_id: int) -> dict[tuple[int, int], Any]:
    """Every stored row equals the fresh replay at the column's scale, and
    the two hold the same (game, team) pairs. Returns the stored rows."""
    stored = stored_ratings(engine, model_id)
    expected = fresh_replay(engine)
    assert set(stored) == set(expected)
    for key, (game_date, season, before, after) in expected.items():
        row = stored[key]
        assert row.game_date == game_date, key
        assert row.season == season, key
        assert abs(row.rating_before - Decimal(repr(before))) <= RATING_TOLERANCE, key
        assert abs(row.rating_after - Decimal(repr(after))) <= RATING_TOLERANCE, key
    return stored


def add_stored_prediction(
    engine: Engine,
    *,
    model_id: int,
    nba_game_id: int,
    home: int,
    away: int,
    tipoff_at: datetime,
    status: str = "open",
    home_won: bool | None = None,
    home_win_prob: str = "0.6000",
    expected_margin: str = "2.5",
    season: str = "2026-27",
) -> int:
    """A model_predictions row written directly (an insert: the trigger
    guards only UPDATE and DELETE)."""
    with engine.begin() as conn:
        return conn.execute(
            text(
                "INSERT INTO model_predictions (model_id, nba_game_id, season, home_team_id, "
                "away_team_id, tipoff_at, home_win_prob, expected_margin, inputs, computed_at, "
                "status, home_won) VALUES (:model_id, :game, :season, :home, :away, :tipoff, "
                ":prob, :margin, CAST(:inputs AS jsonb), :computed, :status, :home_won) "
                "RETURNING id"
            ),
            {
                "model_id": model_id,
                "game": nba_game_id,
                "season": season,
                "home": home,
                "away": away,
                "tipoff": tipoff_at,
                "prob": Decimal(home_win_prob),
                "margin": Decimal(expected_margin),
                "inputs": json.dumps({"stored": "before the run"}),
                "computed": datetime(2026, 11, 1, tzinfo=UTC),
                "status": status,
                "home_won": home_won,
            },
        ).scalar_one()


def prediction_rows(engine: Engine) -> dict[int, Any]:
    """Every model_predictions row by id, with its row version (xmin), so an
    UPDATE that writes equal values still shows."""
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT xmin::text AS row_version, * FROM model_predictions ORDER BY id")
        ).all()
    return {row.id: row for row in rows}


def predictions_by_game(engine: Engine, model_id: int) -> dict[int, Any]:
    """The model's non-void predictions by nba_game_id."""
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT * FROM model_predictions WHERE model_id = :m AND status <> 'void' "
                "ORDER BY id"
            ),
            {"m": model_id},
        ).all()
    return {row.nba_game_id: row for row in rows}


def backtest_rows(engine: Engine, model_id: int) -> list[Any]:
    with engine.connect() as conn:
        return list(
            conn.execute(
                text("SELECT * FROM prediction_backtests WHERE model_id = :m ORDER BY id"),
                {"m": model_id},
            ).all()
        )


def count(engine: Engine, table: str) -> int:
    with engine.connect() as conn:
        return conn.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()

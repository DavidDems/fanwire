"""PREDICTIONS-002: the six predictions tables, as declared in app.predictions.models.

The first half reads the ORM declarations (no database): class and table
names, identity keys, bare-string foreign keys, column types, nullability, and
picks.updated_at's missing onupdate. The second half builds the schema with
Base.metadata.create_all on a real Postgres and checks the server defaults and
that every named constraint and index refuses what it exists to refuse
(IntegrityError carrying the constraint's name).

The migration's copy of this schema is tests/test_migrations_predictions.py;
the trigger is tests/predictions/test_trigger.py.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import BigInteger, Identity, inspect, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError

from app.db import Base, make_engine, make_session_factory
from app.events.models import Team
from app.predictions import models
from app.users.models import User
from tests.clear_tables import clear_tables

_CLASSES = {
    "ModelVersion": "prediction_models",
    "Backtest": "prediction_backtests",
    "TeamRating": "team_ratings",
    "ModelPrediction": "model_predictions",
    "Pick": "picks",
    "LedgerEntry": "points_ledger",
}

# table -> column -> (postgres type, nullable); id is checked separately.
_COLUMNS: dict[str, dict[str, tuple[str, bool]]] = {
    "prediction_models": {
        "key": ("TEXT", False),
        "name": ("TEXT", False),
        "description": ("TEXT", False),
        "params": ("JSONB", False),
        "code_ref": ("TEXT", False),
        "status": ("TEXT", False),
        "featured": ("BOOLEAN", False),
        "created_at": ("TIMESTAMP WITH TIME ZONE", False),
    },
    "prediction_backtests": {
        "model_id": ("BIGINT", False),
        "first_season": ("TEXT", False),
        "last_season": ("TEXT", False),
        "games": ("INTEGER", False),
        "accuracy": ("NUMERIC(5, 4)", False),
        "brier": ("NUMERIC(5, 4)", False),
        "log_loss": ("NUMERIC(6, 4)", False),
        "calibration": ("JSONB", False),
        "code_ref": ("TEXT", False),
        "ran_at": ("TIMESTAMP WITH TIME ZONE", False),
    },
    "team_ratings": {
        "model_id": ("BIGINT", False),
        "team_id": ("BIGINT", False),
        "nba_game_id": ("BIGINT", False),
        "game_date": ("DATE", False),
        "season": ("TEXT", False),
        "rating_before": ("NUMERIC(7, 2)", False),
        "rating_after": ("NUMERIC(7, 2)", False),
    },
    "model_predictions": {
        "model_id": ("BIGINT", False),
        "nba_game_id": ("BIGINT", False),
        "season": ("TEXT", False),
        "home_team_id": ("BIGINT", False),
        "away_team_id": ("BIGINT", False),
        "tipoff_at": ("TIMESTAMP WITH TIME ZONE", False),
        "home_win_prob": ("NUMERIC(5, 4)", False),
        "expected_margin": ("NUMERIC(5, 1)", False),
        "expected_total": ("NUMERIC(5, 1)", True),
        "inputs": ("JSONB", False),
        "computed_at": ("TIMESTAMP WITH TIME ZONE", False),
        "status": ("TEXT", False),
        "home_won": ("BOOLEAN", True),
    },
    "picks": {
        "user_id": ("BIGINT", False),
        "nba_game_id": ("BIGINT", False),
        "season": ("TEXT", False),
        "game_date": ("DATE", False),
        "picked_side": ("TEXT", False),
        "picked_team_id": ("BIGINT", False),
        "model_prediction_id": ("BIGINT", True),
        "model_prob": ("NUMERIC(5, 4)", True),
        "points_if_correct": ("SMALLINT", False),
        "status": ("TEXT", False),
        "created_at": ("TIMESTAMP WITH TIME ZONE", False),
        "updated_at": ("TIMESTAMP WITH TIME ZONE", False),
        "settled_at": ("TIMESTAMP WITH TIME ZONE", True),
    },
    "points_ledger": {
        "user_id": ("BIGINT", False),
        "pick_id": ("BIGINT", False),
        "delta": ("INTEGER", False),
        "kind": ("TEXT", False),
        "season": ("TEXT", False),
        "game_date": ("DATE", False),
        "created_at": ("TIMESTAMP WITH TIME ZONE", False),
    },
}

_FOREIGN_KEYS = {
    ("prediction_backtests", "model_id"): "prediction_models.id",
    ("team_ratings", "model_id"): "prediction_models.id",
    ("team_ratings", "team_id"): "teams.id",
    ("model_predictions", "model_id"): "prediction_models.id",
    ("model_predictions", "home_team_id"): "teams.id",
    ("model_predictions", "away_team_id"): "teams.id",
    ("picks", "user_id"): "users.id",
    ("picks", "picked_team_id"): "teams.id",
    ("picks", "model_prediction_id"): "model_predictions.id",
    ("points_ledger", "user_id"): "users.id",
    ("points_ledger", "pick_id"): "picks.id",
}

# table -> column -> a fragment its server default must contain.
_DEFAULTS = {
    ("prediction_models", "params"): "'{}'",
    ("prediction_models", "featured"): "false",
    ("prediction_models", "created_at"): "now()",
    ("prediction_backtests", "ran_at"): "now()",
    ("model_predictions", "inputs"): "'{}'",
    ("model_predictions", "computed_at"): "now()",
    ("model_predictions", "status"): "'open'",
    ("picks", "status"): "'open'",
    ("picks", "created_at"): "now()",
    ("picks", "updated_at"): "now()",
    ("points_ledger", "created_at"): "now()",
}


def _table(name: str):
    return Base.metadata.tables[name]


# ---------------------------------------------------------------- declarations


@pytest.mark.parametrize(("class_name", "table_name"), sorted(_CLASSES.items()))
def test_each_class_maps_its_table_on_the_shared_base(class_name, table_name):
    cls = getattr(models, class_name)

    assert issubclass(cls, Base)
    assert cls.__tablename__ == table_name
    assert cls.__table__ is _table(table_name)


def test_the_strategy_name_prediction_model_is_not_taken():
    assert not hasattr(models, "PredictionModel")


@pytest.mark.parametrize("table_name", sorted(_CLASSES.values()))
def test_every_id_is_an_always_identity_bigint(table_name):
    column = _table(table_name).c.id

    assert column.primary_key
    assert isinstance(column.type, BigInteger)
    assert isinstance(column.identity, Identity)
    assert column.identity.always is True


@pytest.mark.parametrize("table_name", sorted(_COLUMNS))
def test_columns_types_and_nullability(table_name):
    table = _table(table_name)
    expected = _COLUMNS[table_name]

    assert set(table.c.keys()) == {"id", *expected}
    for name, (type_name, nullable) in expected.items():
        column = table.c[name]
        assert column.type.compile(dialect=postgresql.dialect()) == type_name, name
        assert column.nullable is nullable, name


@pytest.mark.parametrize(("table_column", "target"), sorted(_FOREIGN_KEYS.items()))
def test_foreign_keys_point_at_their_tables(table_column, target):
    table_name, column_name = table_column
    column = _table(table_name).c[column_name]

    assert {fk.target_fullname for fk in column.foreign_keys} == {target}


def test_foreign_keys_are_exactly_the_listed_ones():
    declared = {
        (table_name, column.name)
        for table_name in _CLASSES.values()
        for column in _table(table_name).c
        if column.foreign_keys
    }

    assert declared == set(_FOREIGN_KEYS)


@pytest.mark.parametrize("table_name", ["team_ratings", "model_predictions", "picks"])
def test_nba_game_id_is_a_plain_bigint_never_a_foreign_key(table_name):
    assert not _table(table_name).c.nba_game_id.foreign_keys


def test_picks_updated_at_has_no_onupdate():
    column = _table("picks").c.updated_at

    assert column.onupdate is None
    assert column.server_onupdate is None


# --------------------------------------------------------- create_all schema


@pytest.fixture()
def engine(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield engine
    clear_tables(engine)
    engine.dispose()


@pytest.fixture()
def world(engine):
    """Two users, two teams, one model version; returns ids and a session factory."""
    factory = make_session_factory(engine)
    with factory() as session:
        users = [
            User(cognito_sub=f"sub-{n}", username=f"picker_{n}", date_of_birth=date(1990, 1, 1))
            for n in (1, 2)
        ]
        teams = [
            Team(
                nba_team_id=nba,
                name=name,
                abbreviation=abbr,
                conference="East",
                division="Atlantic",
            )
            for nba, name, abbr in ((1610612738, "Celtics", "BOS"), (1610612752, "Knicks", "NYK"))
        ]
        model = models.ModelVersion(
            key="elo-v1", name="Elo", description="Elo ratings", code_ref="abc123", status="live"
        )
        session.add_all([*users, *teams, model])
        session.commit()
        return {
            "factory": factory,
            "user": users[0].id,
            "other": users[1].id,
            "home": teams[0].id,
            "away": teams[1].id,
            "model": model.id,
        }


def _prediction(world, **overrides):
    values = {
        "model_id": world["model"],
        "nba_game_id": 22600001,
        "season": "2026-27",
        "home_team_id": world["home"],
        "away_team_id": world["away"],
        "tipoff_at": datetime(2026, 12, 1, 0, 30, tzinfo=UTC),
        "home_win_prob": Decimal("0.6100"),
        "expected_margin": Decimal("3.5"),
    }
    values.update(overrides)
    return models.ModelPrediction(**values)


def _pick(world, **overrides):
    values = {
        "user_id": world["user"],
        "nba_game_id": 22600001,
        "season": "2026-27",
        "game_date": date(2026, 11, 30),
        "picked_side": "home",
        "picked_team_id": world["home"],
        "points_if_correct": 14,
    }
    values.update(overrides)
    return models.Pick(**values)


def _ledger(world, pick_id, **overrides):
    values = {
        "user_id": world["user"],
        "pick_id": pick_id,
        "delta": 14,
        "kind": "award",
        "season": "2026-27",
        "game_date": date(2026, 11, 30),
    }
    values.update(overrides)
    return models.LedgerEntry(**values)


def _add(world, *rows) -> list[int]:
    with world["factory"]() as session:
        session.add_all(rows)
        session.commit()
        return [row.id for row in rows]


def _refused(world, constraint: str | set[str], *rows) -> None:
    names = {constraint} if isinstance(constraint, str) else constraint
    with world["factory"]() as session:
        session.add_all(rows)
        with pytest.raises(IntegrityError) as raised:
            session.flush()
        session.rollback()
    assert raised.value.orig.diag.constraint_name in names


def test_server_defaults(engine):
    inspector = inspect(engine)
    for (table_name, column_name), fragment in _DEFAULTS.items():
        columns = {column["name"]: column for column in inspector.get_columns(table_name)}
        default = str(columns[column_name]["default"]).lower()
        assert fragment in default, (table_name, column_name, default)


def test_defaults_fill_a_minimal_row(world):
    [prediction_id] = _add(world, _prediction(world))
    [pick_id] = _add(world, _pick(world))
    with world["factory"]() as session:
        model = session.get(models.ModelVersion, world["model"])
        prediction = session.get(models.ModelPrediction, prediction_id)
        pick = session.get(models.Pick, pick_id)
        assert model.params == {} and model.featured is False and model.created_at is not None
        assert prediction.inputs == {} and prediction.status == "open"
        assert prediction.computed_at is not None and prediction.home_won is None
        assert pick.status == "open" and pick.settled_at is None
        assert pick.created_at is not None and pick.updated_at is not None


def test_a_full_set_of_rows_round_trips(world):
    [prediction_id] = _add(world, _prediction(world, expected_total=Decimal("221.0")))
    [pick_id] = _add(
        world,
        _pick(world, model_prediction_id=prediction_id, model_prob=Decimal("0.6100")),
    )
    _add(
        world,
        _ledger(world, pick_id),
        models.Backtest(
            model_id=world["model"],
            first_season="2015-16",
            last_season="2024-25",
            games=12000,
            accuracy=Decimal("0.6612"),
            brier=Decimal("0.2101"),
            log_loss=Decimal("1.0500"),
            calibration={"bins": []},
            code_ref="abc123",
        ),
        models.TeamRating(
            model_id=world["model"],
            team_id=world["home"],
            nba_game_id=22600001,
            game_date=date(2026, 11, 30),
            season="2026-27",
            rating_before=Decimal("1512.25"),
            rating_after=Decimal("1520.75"),
        ),
    )
    with world["factory"]() as session:
        pick = session.get(models.Pick, pick_id)
        assert pick.model_prediction_id == prediction_id
        assert pick.model_prob == Decimal("0.6100")


def test_create_all_after_drop_all_recreates_the_trigger(engine):
    # drop_all drops the table and its trigger but not the function; the
    # function's CREATE OR REPLACE lets the next create_all succeed.
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    with engine.connect() as conn:
        count = conn.execute(
            text(
                "SELECT count(*) FROM pg_trigger WHERE tgname = 'trg_model_predictions_guard' "
                "AND tgrelid = 'model_predictions'::regclass"
            )
        ).scalar_one()
    assert count == 1


# ---------------------------------------------------------- named constraints


def test_prediction_models_key_is_unique(world):
    _refused(
        world,
        "uq_prediction_models_key",
        models.ModelVersion(key="elo-v1", name="x", description="x", code_ref="x", status="live"),
    )


def test_prediction_models_status_is_checked(world):
    _refused(
        world,
        "ck_prediction_models_status",
        models.ModelVersion(key="b", name="x", description="x", code_ref="x", status="beta"),
    )


def test_only_one_model_is_featured(world):
    def featured(key):
        return models.ModelVersion(
            key=key, name="x", description="x", code_ref="x", status="live", featured=True
        )

    _add(
        world,
        featured("a"),
        models.ModelVersion(key="c", name="x", description="x", code_ref="x", status="retired"),
    )
    _refused(world, "ux_prediction_models_featured", featured("b"))


def test_team_ratings_are_unique_per_model_team_and_game(world):
    def rating():
        return models.TeamRating(
            model_id=world["model"],
            team_id=world["home"],
            nba_game_id=22600001,
            game_date=date(2026, 11, 30),
            season="2026-27",
            rating_before=Decimal("1500.00"),
            rating_after=Decimal("1510.00"),
        )

    _add(world, rating())
    _refused(world, "uq_team_ratings_model_team_game", rating())


@pytest.mark.parametrize("probability", ["-0.0001", "1.0001"])
def test_home_win_prob_is_between_zero_and_one(world, probability):
    _refused(
        world,
        "ck_model_predictions_home_win_prob",
        _prediction(world, home_win_prob=Decimal(probability)),
    )


def test_model_prediction_status_is_checked(world):
    # Postgres evaluates CHECK constraints in name order, and ..._home_won may
    # also reject an unknown status depending on how it is written.
    _refused(
        world,
        {"ck_model_predictions_status", "ck_model_predictions_home_won"},
        _prediction(world, status="pending"),
    )
    with world["factory"]() as session:
        definition = session.execute(
            text(
                "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
                "WHERE conname = 'ck_model_predictions_status'"
            )
        ).scalar_one()
    assert all(f"'{status}'" in definition for status in ("open", "final", "void"))


@pytest.mark.parametrize(
    ("status", "home_won"), [("open", True), ("final", None)], ids=["open_with", "final_without"]
)
def test_model_prediction_home_won_follows_status(world, status, home_won):
    _refused(
        world, "ck_model_predictions_home_won", _prediction(world, status=status, home_won=home_won)
    )


@pytest.mark.parametrize("home_won", [None, True], ids=["void_without", "void_with"])
def test_a_void_prediction_may_carry_a_result_or_not(world, home_won):
    _add(world, _prediction(world, status="void", home_won=home_won))


def test_one_live_prediction_per_model_and_game(world):
    _add(world, _prediction(world, status="void"), _prediction(world))
    _refused(world, "ux_model_predictions_model_game_live", _prediction(world))


def test_picked_side_is_checked(world):
    _refused(world, "ck_picks_picked_side", _pick(world, picked_side="draw"))


@pytest.mark.parametrize("points", [9, 21])
def test_points_if_correct_is_ten_to_twenty(world, points):
    _refused(world, "ck_picks_points_if_correct", _pick(world, points_if_correct=points))


@pytest.mark.parametrize("points", [10, 20])
def test_points_if_correct_bounds_are_inclusive(world, points):
    _add(world, _pick(world, points_if_correct=points, nba_game_id=22600000 + points))


def test_pick_status_is_checked(world):
    _refused(world, "ck_picks_status", _pick(world, status="pending"))


def test_model_prob_needs_a_prediction(world):
    _refused(world, "ck_picks_model_prob", _pick(world, model_prob=Decimal("0.5000")))


def test_a_prediction_needs_model_prob(world):
    [prediction_id] = _add(world, _prediction(world))
    _refused(world, "ck_picks_model_prob", _pick(world, model_prediction_id=prediction_id))


def test_one_live_pick_per_user_and_game(world):
    _add(world, _pick(world, status="void"), _pick(world), _pick(world, user_id=world["other"]))
    _refused(world, "ux_picks_user_game_live", _pick(world))


@pytest.mark.parametrize(
    ("kind", "delta"),
    [("award", -14), ("award", 0), ("reversal", 14), ("reversal", 0), ("bonus", 14)],
)
def test_ledger_kind_follows_the_sign(world, kind, delta):
    [pick_id] = _add(world, _pick(world))
    _refused(world, "ck_points_ledger_kind_sign", _ledger(world, pick_id, kind=kind, delta=delta))


def test_a_reversal_is_negative(world):
    [pick_id] = _add(world, _pick(world))
    _add(world, _ledger(world, pick_id), _ledger(world, pick_id, kind="reversal", delta=-14))

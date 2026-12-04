"""PREDICTIONS-007: the `PredictionModel` Strategy and `EloMov1` (elo-mov-1).

Pure computation over the plain dataclasses `app.events.service` returns
(`FinalGame`, `UpcomingGame`), built directly here: no database.

Every worked number is a literal with the arithmetic beside it, computed from
the task's formulas:
  p_home = 1 / (1 + 10 ** (-(home + H - away) / 400))
  M = (margin + 3) ** 0.8 / (7.5 + 0.006 * winner_diff)
  change = K * M * (S - p_home), K = 20
  expected_margin = (home + H - away) / 28.6
  carryover = 0.75 * rating + 0.25 * 1505
4-place values are compared with pytest.approx(x, abs=5e-5).
"""

from __future__ import annotations

import ast
import dataclasses
import json
import random
import time
import typing
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.events.service import FinalGame, UpcomingGame
from app.predictions.forecasting import elo
from app.predictions.forecasting.base import (
    Forecast,
    PredictionModel,
    RatedGame,
    Ratings,
    TeamRating,
)
from app.predictions.forecasting.elo import (
    EloMov1,
    expected_margin,
    home_rating_change,
    mov_multiplier,
    season_carryover,
    win_probability,
)

FORECASTING_DIR = Path(__file__).resolve().parents[2] / "app" / "predictions" / "forecasting"

# Team ids (teams.id), arbitrary.
A, B, C, D = 11, 12, 13, 14


def _approx(value: float) -> object:
    return pytest.approx(value, abs=5e-5)


def final(
    nba_game_id: int,
    season: str,
    date: datetime,
    home: int,
    away: int,
    home_score: int,
    away_score: int,
    game_type: str | None = "regular",
) -> FinalGame:
    return FinalGame(
        nba_game_id=nba_game_id,
        season=season,
        date=date,
        game_type=game_type,
        starts_at=date.replace(tzinfo=UTC),
        home_team_id=home,
        away_team_id=away,
        home_score=home_score,
        away_score=away_score,
    )


def upcoming(
    nba_game_id: int,
    season: str,
    date: datetime,
    home: int,
    away: int,
    game_type: str = "regular",
) -> UpcomingGame:
    return UpcomingGame(
        nba_game_id=nba_game_id,
        season=season,
        date=date,
        time_tbd=False,
        game_type=game_type,
        starts_at=date.replace(tzinfo=UTC),
        home_team_id=home,
        away_team_id=away,
    )


def as_upcoming(game: FinalGame) -> UpcomingGame:
    return upcoming(
        game.nba_game_id,
        game.season,
        game.date,
        game.home_team_id,
        game.away_team_id,
        game.game_type or "regular",
    )


# The three-game new-franchise replay (criterion "Worked replay").
G1 = final(20300001, "2003-04", datetime(2003, 11, 1, 19, 0), A, B, 110, 100)
G2 = final(20400001, "2004-05", datetime(2004, 11, 1, 19, 0), A, C, 100, 90)
G3 = final(20400002, "2004-05", datetime(2004, 11, 5, 19, 0), C, B, 95, 105)


def four_team_season() -> list[FinalGame]:
    """20 games, 4 teams, one season (2005-06), every team in the first two
    games, varied winners and margins, two games sharing a date."""
    rng = random.Random(41)
    teams = [A, B, C, D]
    games: list[FinalGame] = []
    start = datetime(2005, 11, 1, 19, 0)
    for i in range(20):
        if i < 2:
            home, away = (A, B) if i == 0 else (C, D)
        else:
            home, away = rng.sample(teams, 2)
        home_score = rng.randint(85, 125)
        away_score = rng.randint(85, 125)
        if away_score == home_score:
            away_score += 3
        # Games 0 and 1 share a date; the rest one per day.
        day = 0 if i < 2 else i - 1
        games.append(
            final(
                20500001 + i,
                "2005-06",
                start + timedelta(days=day),
                home,
                away,
                home_score,
                away_score,
            )
        )
    return games


# --- base.py: the dataclasses and the Protocol -----------------------------


def test_base_dataclasses_are_frozen_with_the_contract_fields():
    expected = {
        Forecast: ["home_win_prob", "expected_margin", "expected_total", "inputs"],
        TeamRating: ["team_id", "rating", "season", "last_nba_game_id"],
        RatedGame: [
            "nba_game_id",
            "season",
            "game_type",
            "home_team_id",
            "away_team_id",
            "home_score",
            "away_score",
            "home_before",
            "home_after",
            "away_before",
            "away_after",
            "forecast",
        ],
        Ratings: ["first_season", "teams", "games", "last_nba_game_id"],
    }
    for cls, names in expected.items():
        assert dataclasses.is_dataclass(cls), cls
        assert [f.name for f in dataclasses.fields(cls)] == names, cls
        assert cls.__dataclass_params__.frozen, cls  # type: ignore[attr-defined]

    forecast = Forecast(home_win_prob=0.5, expected_margin=0.0, expected_total=None, inputs={})
    with pytest.raises(dataclasses.FrozenInstanceError):
        forecast.home_win_prob = 0.6  # type: ignore[misc]


def test_prediction_model_is_a_runtime_checkable_protocol_that_elo_mov_1_satisfies():
    assert typing.Protocol in PredictionModel.__mro__
    assert getattr(PredictionModel, "_is_protocol", False)
    assert "key" in typing.get_type_hints(PredictionModel)
    assert callable(getattr(PredictionModel, "replay", None))
    assert callable(getattr(PredictionModel, "predict", None))
    assert isinstance(EloMov1(), PredictionModel)


def test_nothing_in_the_forecasting_package_imports_events_models():
    files = sorted(FORECASTING_DIR.glob("*.py"))
    assert {"base.py", "elo.py"} <= {f.name for f in files}
    for path in files:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                module = node.module or ""
                assert module != "app.events.models", path
                if module == "app.events":
                    assert "models" not in {a.name for a in node.names}, path
            elif isinstance(node, ast.Import):
                assert "app.events.models" not in {a.name for a in node.names}, path


# --- elo.py: constants and params() ----------------------------------------


def test_module_constants():
    assert elo.K == 20
    assert elo.HOME_ADVANTAGE == 100
    assert elo.START_RATING == 1500
    assert elo.NEW_FRANCHISE_RATING == 1300
    assert elo.SEASON_CARRYOVER == 0.75
    assert elo.SEASON_MEAN == 1505
    assert elo.MARGIN_DIVISOR == 28.6
    assert elo.NEUTRAL_GAME_TYPES == frozenset({"cup-final"})
    assert isinstance(elo.NEUTRAL_GAME_TYPES, frozenset)
    assert isinstance(elo.MOV_FORMULA_VERIFIED, bool)


def test_the_mov_formula_is_verified():
    # PREDICTIONS-012: scripts/elo_538_check.py exited 0 against 538's
    # nbaallelo.csv on 2026-12-04 (ADR 0040 item 8), the only condition
    # under which the flag may be true.
    assert elo.MOV_FORMULA_VERIFIED is True
    assert EloMov1().params()["mov_formula_verified"] is True


def test_key_and_params_are_json_safe_and_equal_the_constants():
    assert EloMov1.key == "elo-mov-1"
    assert EloMov1().key == "elo-mov-1"

    params = EloMov1().params()
    assert set(params) == {
        "k",
        "home_advantage",
        "start_rating",
        "new_franchise_rating",
        "season_carryover",
        "season_mean",
        "margin_divisor",
        "neutral_game_types",
        "mov_formula",
        "mov_formula_verified",
    }
    assert params["k"] == elo.K
    assert params["home_advantage"] == elo.HOME_ADVANTAGE
    assert params["start_rating"] == elo.START_RATING
    assert params["new_franchise_rating"] == elo.NEW_FRANCHISE_RATING
    assert params["season_carryover"] == elo.SEASON_CARRYOVER
    assert params["season_mean"] == elo.SEASON_MEAN
    assert params["margin_divisor"] == elo.MARGIN_DIVISOR
    assert isinstance(params["neutral_game_types"], list)
    assert frozenset(params["neutral_game_types"]) == elo.NEUTRAL_GAME_TYPES
    assert isinstance(params["mov_formula"], str) and params["mov_formula"]
    assert params["mov_formula_verified"] is elo.MOV_FORMULA_VERIFIED
    # JSON-safe: round-trips unchanged.
    assert json.loads(json.dumps(params)) == params


# --- elo.py: the worked examples -------------------------------------------


def test_worked_example_home_win():
    # home 1500, away 1500, H = 100, home wins 110-100.
    # p = 1 / (1 + 10 ** (-(1500 + 100 - 1500) / 400)) = 1 / (1 + 10 ** -0.25) = 0.6401
    assert win_probability(1500, 1500, 100) == _approx(0.6401)
    # winner_diff = 1500 + 100 - 1500 = 100
    # M = 13 ** 0.8 / (7.5 + 0.006 * 100) = 7.7831 / 8.1 = 0.9609
    assert mov_multiplier(10, 100) == _approx(0.9609)
    # change = 20 * 0.96088 * (1 - 0.64006) = +6.9171
    change = home_rating_change(1500, 1500, 110, 100, 100)
    assert change == _approx(6.9171)
    assert 1500 + change == _approx(1506.9171)
    assert 1500 - change == _approx(1493.0829)
    # margin = (1500 + 100 - 1500) / 28.6 = 3.4965
    assert expected_margin(1500, 1500, 100) == _approx(3.4965)


def test_worked_example_upset():
    # home 1600, away 1450, H = 100, away wins 105-95.
    # p = 1 / (1 + 10 ** (-(1600 + 100 - 1450) / 400)) = 1 / (1 + 10 ** -0.625) = 0.8083
    assert win_probability(1600, 1450, 100) == _approx(0.8083)
    # winner_diff = 1450 - (1600 + 100) = -250
    # M = 13 ** 0.8 / (7.5 + 0.006 * -250) = 7.7831 / 6.0 = 1.2972
    assert mov_multiplier(10, -250) == _approx(1.2972)
    # change = 20 * 1.29719 * (0 - 0.80832) = -20.9708
    change = home_rating_change(1600, 1450, 95, 105, 100)
    assert change == _approx(-20.9708)
    assert 1600 + change == _approx(1579.0292)
    assert 1450 - change == _approx(1470.9708)
    # margin = (1600 + 100 - 1450) / 28.6 = 250 / 28.6 = 8.7413
    assert expected_margin(1600, 1450, 100) == _approx(8.7413)


def test_worked_example_neutral_cup_final():
    # home 1550, away 1500, H = 0 (cup-final), home wins 120-110.
    assert "cup-final" in elo.NEUTRAL_GAME_TYPES
    # p = 1 / (1 + 10 ** (-(1550 + 0 - 1500) / 400)) = 1 / (1 + 10 ** -0.125) = 0.5715
    assert win_probability(1550, 1500, 0) == _approx(0.5715)
    # winner_diff = 1550 - 1500 = 50; M = 13 ** 0.8 / (7.5 + 0.3) = 7.7831 / 7.8 = 0.9978
    assert mov_multiplier(10, 50) == _approx(0.9978)
    # change = 20 * 0.99784 * (1 - 0.57146) = +8.5522
    assert home_rating_change(1550, 1500, 120, 110, 0) == _approx(8.5522)
    # margin = 50 / 28.6 = 1.7483
    assert expected_margin(1550, 1500, 0) == _approx(1.7483)


def test_predict_a_cup_final_uses_no_home_advantage():
    season = "2024-25"
    ratings = Ratings(
        first_season="2003-04",
        teams={
            A: TeamRating(team_id=A, rating=1550.0, season=season, last_nba_game_id=22400100),
            B: TeamRating(team_id=B, rating=1500.0, season=season, last_nba_game_id=22400101),
        },
        games=(),
        last_nba_game_id=22400101,
    )
    game = upcoming(62400001, season, datetime(2024, 12, 17, 20, 30), A, B, "cup-final")
    forecast = EloMov1().predict(game, ratings)
    # Same as the neutral worked example: p = 0.5715, margin = 50 / 28.6 = 1.7483.
    assert forecast.home_win_prob == _approx(0.5715)
    assert forecast.expected_margin == _approx(1.7483)
    assert forecast.inputs["home_advantage"] == 0

    # The same game as a regular game gets H = 100:
    # p = 1 / (1 + 10 ** (-(1550 + 100 - 1500) / 400)) = 1 / (1 + 10 ** -0.375) = 0.7034
    regular = EloMov1().predict(dataclasses.replace(game, game_type="regular"), ratings)
    assert regular.inputs["home_advantage"] == 100
    assert regular.home_win_prob == _approx(0.7034)


def test_replay_a_cup_final_uses_no_home_advantage():
    game = final(62400001, "2024-25", datetime(2024, 12, 17, 20, 30), A, B, 110, 100, "cup-final")
    (rated,) = EloMov1().replay([game]).games
    # Both start at 1500 with H = 0: p = 0.5.
    assert rated.forecast.home_win_prob == _approx(0.5)
    assert rated.forecast.inputs["home_advantage"] == 0
    # winner_diff = 0; M = 13 ** 0.8 / 7.5 = 1.03775; change = 20 * 1.03775 * 0.5 = +10.3775
    assert rated.home_after == _approx(1510.3775)
    assert rated.away_after == _approx(1489.6225)


def test_season_carryover():
    # 0.75 * 1754 + 0.25 * 1505 = 1315.5 + 376.25 = 1691.75 (538's article: 1692)
    assert season_carryover(1754) == _approx(1691.75)
    # 0.75 * 1700 + 0.25 * 1505 = 1275 + 376.25 = 1651.25
    assert season_carryover(1700) == _approx(1651.25)


# --- replay: the new-franchise worked replay and the start rule -------------


def test_worked_replay_with_a_new_franchise():
    ratings = EloMov1().replay([G1, G2, G3])
    g1, g2, g3 = ratings.games
    assert [g.nba_game_id for g in ratings.games] == [
        G1.nba_game_id,
        G2.nba_game_id,
        G3.nba_game_id,
    ]

    # G1 (2003-04): A 1500 v B 1500, A wins 110-100: change +6.9171 (the home-win example).
    assert (g1.home_team_id, g1.away_team_id) == (A, B)
    assert g1.home_before == 1500
    assert g1.away_before == 1500
    assert g1.home_after == _approx(1506.9171)
    assert g1.away_after == _approx(1493.0829)

    # G2 (2004-05): A reverted 0.75 * 1506.9171 + 376.25 = 1506.4378;
    # C's first game, a later season than 2003-04, so 1300.
    assert (g2.home_team_id, g2.away_team_id) == (A, C)
    assert g2.home_before == _approx(1506.4378)
    assert g2.away_before == 1300.0
    # p = 1 / (1 + 10 ** (-(1506.4378 + 100 - 1300) / 400)) = 0.8537
    # winner_diff = 306.4378; M = 13 ** 0.8 / (7.5 + 0.006 * 306.4378) = 7.7831 / 9.3386 = 0.8334
    # change = 20 * 0.8334 * (1 - 0.8537) = +2.4385
    assert g2.home_after == _approx(1508.8763)
    assert g2.away_after == _approx(1297.5615)

    # G3 (2004-05): C home 1297.5615 (same season, no carryover);
    # B reverted 0.75 * 1493.0829 + 376.25 = 1496.0622.
    # p = 1 / (1 + 10 ** (-(1297.5615 + 100 - 1496.0622) / 400)) = 0.3619
    # B wins: winner_diff = 1496.0622 - 1397.5615 = 98.5006
    # M = 7.7831 / (7.5 + 0.006 * 98.5006) = 0.9619; change = 20 * 0.9619 * (0 - 0.3619) = -6.9631
    assert (g3.home_team_id, g3.away_team_id) == (C, B)
    assert g3.home_before == _approx(1297.5615)
    assert g3.away_before == _approx(1496.0622)
    assert g3.home_after == _approx(1290.5984)
    assert g3.away_after == _approx(1503.0253)

    assert ratings.first_season == "2003-04"
    assert ratings.teams[C].season == "2004-05"
    assert ratings.teams[A].rating == _approx(1508.8763)
    assert ratings.teams[B].rating == _approx(1503.0253)
    assert ratings.teams[C].rating == _approx(1290.5984)
    assert ratings.teams[A].last_nba_game_id == G2.nba_game_id
    assert ratings.teams[B].last_nba_game_id == G3.nba_game_id
    assert ratings.teams[C].last_nba_game_id == G3.nba_game_id
    assert ratings.last_nba_game_id == G3.nba_game_id


def test_start_rule_a_team_in_the_first_season_starts_at_1500():
    late = final(20300050, "2003-04", datetime(2004, 3, 1, 19, 0), C, A, 99, 101)
    ratings = EloMov1().replay([G1, late])
    # C's first game is late in 2003-04, still the first season: 1500, no carryover.
    assert ratings.games[1].home_before == 1500
    assert ratings.first_season == "2003-04"


def test_start_rule_a_team_first_seen_later_starts_at_1300_with_no_carryover():
    ratings = EloMov1().replay([G1, G2])
    # C first appears in 2004-05: exactly 1300, not 0.75 * 1300 + 376.25 = 1351.25.
    assert ratings.games[1].away_before == 1300.0


def test_carryover_applies_only_across_a_season_change():
    same_season = final(20300002, "2003-04", datetime(2003, 11, 3, 19, 0), B, A, 100, 104)
    next_season = final(20400003, "2004-05", datetime(2004, 11, 2, 19, 0), A, B, 100, 98)
    ratings = EloMov1().replay([G1, same_season, next_season])
    g1, g2, g3 = ratings.games
    # Same season: the previous game's after, unchanged.
    assert g2.home_before == g1.away_after  # B
    assert g2.away_before == g1.home_after  # A
    # Next season: carryover of the previous after.
    assert g3.home_before == _approx(season_carryover(g2.away_after))  # A
    assert g3.away_before == _approx(season_carryover(g2.home_after))  # B
    assert g3.home_before != g2.away_after


# --- replay: zero-sum, order, skips -----------------------------------------


def test_zero_sum_over_a_20_game_four_team_replay():
    ratings = EloMov1().replay(four_team_season())
    assert len(ratings.games) == 20
    for g in ratings.games:
        assert g.home_after - g.home_before == -(g.away_after - g.away_before), g.nba_game_id
    # One season, no new team: the ratings still sum to 4 * 1500.
    assert set(ratings.teams) == {A, B, C, D}
    assert sum(t.rating for t in ratings.teams.values()) == pytest.approx(4 * 1500, abs=1e-9)


def test_replay_order_does_not_depend_on_input_order():
    games = four_team_season() + [G1, G2, G3]
    model = EloMov1()
    in_order = model.replay(sorted(games, key=lambda g: (g.date, g.nba_game_id)))
    shuffled = list(games)
    random.Random(7).shuffle(shuffled)
    assert model.replay(list(reversed(games))) == in_order
    assert model.replay(shuffled) == in_order
    assert model.replay(games) == in_order
    assert [g.nba_game_id for g in in_order.games] == [
        g.nba_game_id for g in sorted(games, key=lambda g: (g.date, g.nba_game_id))
    ]


def test_same_date_games_apply_in_nba_game_id_order():
    day = datetime(2003, 11, 1, 19, 0)
    first = final(20300010, "2003-04", day, A, B, 110, 100)
    # Same date, later id: applied second whatever the input order.
    second = final(20300011, "2003-04", day, C, A, 100, 90)
    for order in ([first, second], [second, first]):
        ratings = EloMov1().replay(order)
        g_first, g_second = ratings.games
        assert (g_first.nba_game_id, g_second.nba_game_id) == (20300010, 20300011)
        # A's rating carries from the first game into the second.
        assert g_second.away_before == g_first.home_after


def test_a_zero_zero_game_is_skipped():
    blank = final(20300099, "2003-04", datetime(2003, 11, 2, 19, 0), B, A, 0, 0)
    later = final(20300100, "2003-04", datetime(2003, 11, 3, 19, 0), A, B, 101, 99)
    with_blank = EloMov1().replay([G1, blank, later])
    assert 20300099 not in {g.nba_game_id for g in with_blank.games}
    assert with_blank == EloMov1().replay([G1, later])


def test_a_scored_tie_raises_value_error_naming_the_game():
    tie = final(20300077, "2003-04", datetime(2003, 11, 2, 19, 0), B, A, 100, 100)
    with pytest.raises(ValueError, match="20300077"):
        EloMov1().replay([G1, tie])


# --- predict ----------------------------------------------------------------


def test_predict_inputs_have_exactly_the_contract_keys_and_are_json_safe():
    ratings = EloMov1().replay([G1])
    game = upcoming(20400010, "2004-05", datetime(2004, 11, 1, 19, 0), A, B)
    forecast = EloMov1().predict(game, ratings)
    assert set(forecast.inputs) == {
        "home_rating",
        "away_rating",
        "home_advantage",
        "home_last_game",
        "away_last_game",
        "last_game",
    }
    assert forecast.expected_total is None
    json.dumps(forecast.inputs)


def test_predict_applies_carryover_when_the_season_changed():
    ratings = EloMov1().replay([G1])
    game = upcoming(20400010, "2004-05", datetime(2004, 11, 1, 19, 0), A, B)
    forecast = EloMov1().predict(game, ratings)
    # A: 0.75 * 1506.9171 + 376.25 = 1506.4378; B: 0.75 * 1493.0829 + 376.25 = 1496.0622
    assert forecast.inputs["home_rating"] == _approx(1506.4378)
    assert forecast.inputs["away_rating"] == _approx(1496.0622)
    assert forecast.inputs["home_rating"] == round(forecast.inputs["home_rating"], 4)
    assert forecast.inputs["away_rating"] == round(forecast.inputs["away_rating"], 4)
    assert forecast.inputs["home_advantage"] == 100
    assert forecast.inputs["home_last_game"] == G1.nba_game_id
    assert forecast.inputs["away_last_game"] == G1.nba_game_id
    assert forecast.inputs["last_game"] == G1.nba_game_id
    # p = 1 / (1 + 10 ** (-(1506.4378 + 100 - 1496.0622) / 400)) = 0.6537
    assert forecast.home_win_prob == _approx(0.6537)
    # margin = (1506.4378 + 100 - 1496.0622) / 28.6 = 110.3756 / 28.6 = 3.8593
    assert forecast.expected_margin == _approx(3.8593)


def test_predict_uses_the_rating_unchanged_in_the_same_season():
    ratings = EloMov1().replay([G1])
    game = upcoming(20300010, "2003-04", datetime(2003, 11, 4, 19, 0), A, B)
    forecast = EloMov1().predict(game, ratings)
    assert forecast.inputs["home_rating"] == _approx(1506.9171)
    assert forecast.inputs["away_rating"] == _approx(1493.0829)


def test_predict_starts_an_absent_team_per_the_start_rule():
    ratings = EloMov1().replay([G1])
    # Later season: absent C starts at 1300, A carried over to 1506.4378.
    later = EloMov1().predict(upcoming(20400010, "2004-05", datetime(2004, 11, 1), A, C), ratings)
    assert later.inputs["away_rating"] == 1300.0
    assert later.inputs["away_last_game"] is None
    # p = 1 / (1 + 10 ** (-(1506.4378 + 100 - 1300) / 400)) = 0.8537
    assert later.home_win_prob == _approx(0.8537)
    # The first season: absent C starts at 1500.
    first = EloMov1().predict(upcoming(20300010, "2003-04", datetime(2003, 11, 4), C, D), ratings)
    assert first.inputs["home_rating"] == 1500.0
    assert first.inputs["away_rating"] == 1500.0
    assert first.inputs["home_last_game"] is None
    assert first.inputs["away_last_game"] is None
    # p = 1 / (1 + 10 ** -0.25) = 0.6401
    assert first.home_win_prob == _approx(0.6401)


def test_each_rated_game_forecast_equals_predict_from_the_ratings_before_it():
    later = [
        final(20400004, "2004-05", datetime(2004, 11, 9, 19, 0), B, A, 112, 108),
        final(20400005, "2004-05", datetime(2004, 11, 12, 19, 0), A, C, 97, 104),
        final(62400009, "2004-05", datetime(2004, 12, 12, 19, 0), C, B, 120, 111, "cup-final"),
    ]
    games = [G1, G2, G3, *later]
    model = EloMov1()
    full = model.replay(games)
    assert len(full.games) == len(games)
    for i in range(1, len(games)):
        before = model.replay(games[:i])
        assert full.games[i].forecast == model.predict(as_upcoming(games[i]), before), games[
            i
        ].nba_game_id


# --- performance ------------------------------------------------------------


def test_replay_of_30000_games_is_fast():
    rng = random.Random(2003)
    teams = list(range(1, 31))
    games: list[FinalGame] = []
    per_season = 30_000 // 23 + 1
    game_id = 1
    for s in range(23):
        season = f"{2003 + s}-{(4 + s) % 100:02d}"
        start = datetime(2003 + s, 10, 25, 19, 0)
        for k in range(per_season):
            if len(games) == 30_000:
                break
            home, away = rng.sample(teams, 2)
            home_score = rng.randint(80, 130)
            away_score = rng.randint(80, 130)
            if home_score == away_score:
                home_score += 1
            games.append(
                final(
                    game_id,
                    season,
                    start + timedelta(hours=k // 8 * 24),
                    home,
                    away,
                    home_score,
                    away_score,
                )
            )
            game_id += 1
    assert len(games) == 30_000

    started = time.perf_counter()
    ratings = EloMov1().replay(games)
    elapsed = time.perf_counter() - started
    print(f"replay of 30,000 games: {elapsed:.3f} s")
    assert len(ratings.games) == 30_000
    assert elapsed < 10

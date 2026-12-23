"""The fit (RATINGS-002): coordinate search, the objective and constants.py."""

from __future__ import annotations

import dataclasses
import random

import pytest

from app.ratings.evaluate import Windows, season_range
from app.ratings.fit import (
    FitData,
    ParamSpec,
    coordinate_search,
    fit,
    objective,
    pm_per_100,
    render_constants,
)
from app.ratings.params import STARTING_PARAMS, RatingParams
from app.ratings.replay import replay
from tests.ratings.support import five, game


def test_pm_per_100_is_plus_minus_over_on_court_possessions():
    # a line of 1440 s in a team of 14400 s is on court half the game (share 0.5);
    # +5 over 100 possessions * 0.5 = 50 on-court possessions: 10 per 100
    assert pm_per_100(5, 1440, 14400, 100.0) == pytest.approx(10.0)


def test_coordinate_search_finds_a_quadratic_minimum_within_bounds():
    specs = [ParamSpec("x", 0.0, -10.0, 10.0, 1.0), ParamSpec("y", 0.0, -10.0, 10.0, 1.0)]

    def f(values):
        return (values["x"] - 3) ** 2 + (values["y"] + 2) ** 2

    best, value = coordinate_search(f, specs, sweeps=12)
    assert best["x"] == pytest.approx(3.0, abs=0.05)
    assert best["y"] == pytest.approx(-2.0, abs=0.05)
    assert value < 0.01
    assert coordinate_search(f, specs, sweeps=12) == (best, value)  # deterministic


def test_coordinate_search_respects_bounds_and_never_does_worse_than_the_start():
    specs = [ParamSpec("x", 5.0, 0.0, 6.0, 2.0)]
    best, value = coordinate_search(lambda v: -v["x"], specs, sweeps=5)
    assert best["x"] == pytest.approx(6.0)
    best, value = coordinate_search(lambda v: 1.0, specs, sweeps=3)
    assert best["x"] == 5.0 and value == 1.0


def _season_games():
    rng = random.Random(2)
    games, number = [], 0
    for s, season in enumerate(season_range("1981-82", "1984-85")):
        for _ in range(60):
            number += 1
            home, away = rng.sample([10, 20, 30, 40, 50, 60], 2)
            skill = {10: 8, 20: 4, 30: 0, 40: 0, 50: -4, 60: -8}
            margin = skill[home] - skill[away] + rng.randint(-8, 14) or 1
            games.append(
                game(
                    number,
                    (home, five(home, home * 10, fga=20, pts=4)),
                    (away, five(away, away * 10, fga=20, pts=4)),
                    scores=(100 + margin, 100),
                    season=season,
                )
            )
    return games


WINDOWS = Windows(
    fit=season_range("1981-82", "1984-85"),
    validation=season_range("1984-85", "1984-85"),
    report=season_range("1984-85", "1984-85"),
)


def test_the_objective_is_the_lineup_log_loss_plus_ridge_on_the_fit_seasons():
    games = _season_games()
    data = FitData(games, fit_seasons=WINDOWS.fit, pm_seasons=())
    base = objective(STARTING_PARAMS, data, pm_weight=0.0, ridge=0.0)
    assert base.pm_error is None
    assert 0.3 < base.log_loss < 1.5
    assert base.total == pytest.approx(base.log_loss)
    # ridge is zero at the starting values and positive away from them
    at_start = objective(STARTING_PARAMS, data, pm_weight=0.0, ridge=1.0)
    away = objective(dataclasses.replace(STARTING_PARAMS, k=STARTING_PARAMS.k * 2), data, 0.0, 1.0)
    assert at_start.ridge == 0.0 and away.ridge > 0.0


def test_the_plus_minus_term_scores_g_against_each_lines_plus_minus_per_100():
    games = []
    for n, g in enumerate(_season_games()[:40]):
        lines = tuple(
            dataclasses.replace(x, plus_minus=(5 if x.team_id == g.home_team_id else -5))
            for x in g.lines
        )
        games.append(dataclasses.replace(g, lines=lines))
    data = FitData(games, fit_seasons=WINDOWS.fit, pm_seasons=season_range("1981-82", "1984-85"))
    with_pm = objective(STARTING_PARAMS, data, pm_weight=0.5, ridge=0.0)
    assert with_pm.pm_error is not None and with_pm.pm_error >= 0
    assert with_pm.total == pytest.approx(with_pm.log_loss + 0.5 * with_pm.pm_error)


def test_fit_improves_on_its_start_picks_its_pm_weight_on_validation_and_is_deterministic():
    games = _season_games()
    first = fit(games, WINDOWS, pm_weights=(0.0, 0.05), sweeps=1, parameters=("k", "home_edge"))
    second = fit(games, WINDOWS, pm_weights=(0.0, 0.05), sweeps=1, parameters=("k", "home_edge"))
    assert first == second
    assert first.pm_weight in (0.0, 0.05)
    start = objective(STARTING_PARAMS, FitData(games, WINDOWS.fit, ()), 0.0, 0.0).log_loss
    assert first.objective.log_loss <= start + 1e-12
    assert first.params.weights == STARTING_PARAMS.weights  # not asked to fit them


def test_constants_render_to_python_that_parses_and_replays():
    games = _season_games()
    result = fit(games, WINDOWS, pm_weights=(0.0,), sweeps=1, parameters=("k",))
    source = render_constants(
        result, WINDOWS, dataset_downloaded="2026-12-19", fitted_on="2026-12-21"
    )
    namespace: dict = {}
    exec(compile(source, "constants.py", "exec"), namespace)  # noqa: S102 -- our own output
    assert namespace["FITTED"] is True
    assert namespace["DATASET_DOWNLOADED"] == "2026-12-19"
    assert namespace["FITTED_ON"] == "2026-12-21"
    assert namespace["FIT_WINDOW"] == (WINDOWS.fit[0], WINDOWS.fit[-1])
    params = RatingParams(**namespace["PARAMS"])
    assert params.k == pytest.approx(result.params.k)
    assert replay(games[:20], params).teams


def test_constants_carry_the_report_scores_when_given_and_none_otherwise():
    games = _season_games()
    result = fit(games, WINDOWS, pm_weights=(0.0,), sweeps=1, parameters=("k",))
    scores = {"games": 12, "lineup": {"brier": 0.2}, "delta_brier": -0.01}

    def read(**kwargs):
        source = render_constants(
            result, WINDOWS, dataset_downloaded="2026-12-19", fitted_on="2026-12-21", **kwargs
        )
        namespace: dict = {}
        exec(compile(source, "constants.py", "exec"), namespace)  # noqa: S102 -- our own output
        return namespace["REPORT_SCORES"]

    assert read(report_scores=scores) == scores
    assert read() is None


def test_a_fit_can_start_from_given_params_and_keeps_what_it_is_not_asked_to_fit():
    rule = dataclasses.replace(STARTING_PARAMS, deviation_scale=3.0, anchor=0.9, home_edge=85.0)

    result = fit(_season_games(), WINDOWS, pm_weights=(0.0,), parameters=(), start=rule)

    assert result.params == rule


def test_the_rendered_constants_carry_every_field_of_the_params():
    rule = dataclasses.replace(
        STARTING_PARAMS,
        anchor=0.9,
        deviation_scale=3.0,
        reliability_minutes=0.1,
        forecast_temperature=0.8,
    )
    result = fit(_season_games(), WINDOWS, pm_weights=(0.0,), parameters=(), start=rule)
    source = render_constants(
        result, WINDOWS, dataset_downloaded="2026-12-21", fitted_on="2026-12-23"
    )
    namespace: dict = {}
    exec(compile(source, "constants.py", "exec"), namespace)  # noqa: S102 -- our own output

    assert RatingParams(**namespace["PARAMS"]) == rule

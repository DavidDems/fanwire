"""The fit: every constant chosen to predict future games (ADR 0058 item 4).

The objective of a parameter set is the walk-forward log loss of the lineup
forecast on the fit seasons, plus `pm_weight` times how far each line's G is
from its plus-minus per 100 possessions (on the seasons that have plus-minus),
plus a ridge pull toward the design's starting values. Plus-minus only enters
the fit, never a game's G. The search is coordinate by coordinate, standard
library only. `pm_weight` is chosen on the validation seasons inside the fit
window: each candidate weight is fitted on the other fit seasons and scored on
the validation seasons by log loss alone.
"""

from __future__ import annotations

import dataclasses
import pprint
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from app.events.service import RatingGame
from app.predictions import metrics
from app.ratings import computation as c
from app.ratings.evaluate import Windows, season_range
from app.ratings.params import STARTING_PARAMS, STAT_NAMES, RatingParams
from app.ratings.replay import Replayer

# Plus-minus is recorded from 1996-97 (EVENTS-025).
PLUS_MINUS_SEASONS = season_range("1996-97", "2004-05")
DEFAULT_PM_WEIGHTS = (0.0, 0.002, 0.01, 0.05)
DEFAULT_RIDGE = 1e-4
MARGIN_CAPS: tuple[float | None, ...] = (None, 10.0, 15.0, 20.0, 25.0)


@dataclass(frozen=True)
class ParamSpec:
    name: str
    start: float
    low: float
    high: float
    step: float
    integer: bool = False


def _table() -> dict[str, ParamSpec]:
    start = STARTING_PARAMS
    specs = [ParamSpec(f"weights.{n}", start.weights[n], -2.0, 2.0, 0.1) for n in STAT_NAMES]
    specs += [
        ParamSpec("k", start.k, 0.02, 3.0, 0.1),
        ParamSpec("home_edge", start.home_edge, 0.0, 200.0, 15.0),
        ParamSpec("r0", start.r0, 1300.0, 1500.0, 25.0),
        ParamSpec("carryover", start.carryover, 0.3, 1.0, 0.1),
        ParamSpec("uncertainty_b", start.uncertainty_b, 0.0, 4.0, 0.5),
        ParamSpec("uncertainty_h", start.uncertainty_h, 2_000.0, 200_000.0, 5_000.0),
        ParamSpec("projection_games", float(start.projection_games), 3.0, 25.0, 3.0, True),
    ]
    return {s.name: s for s in specs}


SPECS = _table()
NUMERIC_NAMES = tuple(SPECS)
DISCRETE_NAMES = ("margin_cap", "spread_rescale")


def params_from_values(values: Mapping[str, float], base: RatingParams) -> RatingParams:
    """`base` with the named numeric parameters set (`weights.<stat>` sets one
    weight)."""
    weights = dict(base.weights)
    fields: dict[str, object] = {}
    for name, value in values.items():
        if name.startswith("weights."):
            weights[name.removeprefix("weights.")] = float(value)
        elif SPECS[name].integer:
            fields[name] = round(value)
        else:
            fields[name] = float(value)
    return dataclasses.replace(base, weights=weights, **fields)  # type: ignore[arg-type]


def values_of(params: RatingParams) -> dict[str, float]:
    values = {f"weights.{n}": float(params.weights.get(n, 0.0)) for n in STAT_NAMES}
    for name in NUMERIC_NAMES:
        if not name.startswith("weights."):
            values[name] = float(getattr(params, name))
    return values


def pm_per_100(plus_minus: int, seconds: int, team_seconds: int, possessions: float) -> float:
    """A line's plus-minus per 100 on-court possessions."""
    return 100 * plus_minus / (c.on_court_share(seconds, team_seconds) * possessions)


@dataclass(frozen=True)
class Objective:
    log_loss: float
    pm_error: float | None
    ridge: float
    total: float


class FitData:
    """The games a fit replays: all games up to the last fit season, scored on
    `fit_seasons`, with plus-minus read on `pm_seasons`."""

    def __init__(
        self,
        games: Sequence[RatingGame],
        fit_seasons: Sequence[str],
        pm_seasons: Sequence[str],
    ) -> None:
        self.fit_seasons = frozenset(fit_seasons)
        self.pm_seasons = frozenset(pm_seasons)
        last = max(self.fit_seasons)
        self.games = [
            g for g in sorted(games, key=lambda g: (g.date, g.nba_game_id)) if g.season <= last
        ]


def _ridge_penalty(params: RatingParams) -> float:
    values = values_of(params)
    return sum(((values[n] - SPECS[n].start) / SPECS[n].step) ** 2 for n in NUMERIC_NAMES)


def objective(
    params: RatingParams, data: FitData, pm_weight: float, ridge: float = DEFAULT_RIDGE
) -> Objective:
    replayer = Replayer(params)
    pairs: list[metrics.Pair] = []
    pm_num = pm_den = 0.0
    for game in data.games:
        scored = game.season in data.fit_seasons
        if scored:
            p = replayer.forecast(game)
            if p is not None:
                pairs.append((p, game.home_score > game.away_score))
        replayer.step(game)
        if game.season in data.pm_seasons:
            num, den = _pm_error(game, replayer)
            pm_num += num
            pm_den += den
    loss = metrics.log_loss(pairs)
    if loss is None:
        raise ValueError("the fit seasons have no forecastable game")
    pm_error = pm_num / pm_den if pm_den > 0 else None
    penalty = ridge * _ridge_penalty(params)
    total = loss + penalty + (pm_weight * pm_error if pm_error is not None else 0.0)
    return Objective(log_loss=loss, pm_error=pm_error, ridge=penalty, total=total)


def _pm_error(game: RatingGame, replayer: Replayer) -> tuple[float, float]:
    """(share-weighted squared gap between G and plus-minus per 100, share-weighted
    squared plus-minus per 100) over the game's lines that have a plus-minus."""
    sides = c.split_game(game)
    if sides is None:
        return 0.0, 0.0
    num = den = 0.0
    for lines in (sides.home, sides.away):
        team_seconds = sum(x.seconds for x in lines)
        for line in lines:
            if line.plus_minus is None:
                continue
            share = c.on_court_share(line.seconds, team_seconds)
            pm = pm_per_100(line.plus_minus, line.seconds, team_seconds, sides.possessions)
            g = replayer.run.players[line.player_id][-1].g
            num += share * (g - pm) ** 2
            den += share * pm**2
    return num, den


def coordinate_search(
    f: Callable[[dict[str, float]], float],
    specs: Sequence[ParamSpec],
    sweeps: int,
) -> tuple[dict[str, float], float]:
    """Minimise `f` by moving one named value at a time by +/- its step (kept
    inside its bounds), taking the best strict improvement; a sweep that moves
    nothing halves every step. Deterministic, and never worse than the start."""
    values = {s.name: s.start for s in specs}
    steps = {s.name: s.step for s in specs}
    cache: dict[tuple[float, ...], float] = {}

    def score(candidate: dict[str, float]) -> float:
        key = tuple(candidate[s.name] for s in specs)
        if key not in cache:
            cache[key] = f(dict(candidate))
        return cache[key]

    best = score(values)
    for _ in range(sweeps):
        moved = False
        for spec in specs:
            options = []
            for sign in (1, -1):
                value = min(spec.high, max(spec.low, values[spec.name] + sign * steps[spec.name]))
                if spec.integer:
                    value = float(round(value))
                if value != values[spec.name]:
                    options.append(value)
            winner = None
            for value in options:
                trial = {**values, spec.name: value}
                result = score(trial)
                if result < best:
                    best, winner = result, value
            if winner is not None:
                values[spec.name] = winner
                moved = True
        if not moved:
            steps = {name: step / 2 for name, step in steps.items()}
    return values, best


@dataclass(frozen=True)
class FitResult:
    params: RatingParams
    objective: Objective
    pm_weight: float
    validation_log_loss: dict[float, float]
    evaluations: int


def _search(
    games: Sequence[RatingGame],
    seasons: Sequence[str],
    pm_seasons: Sequence[str],
    pm_weight: float,
    ridge: float,
    start: RatingParams,
    names: Sequence[str],
    sweeps: int,
    counter: list[int],
    discrete: bool,
) -> RatingParams:
    data = FitData(games, seasons, pm_seasons)
    specs = [dataclasses.replace(SPECS[n], start=values_of(start)[n]) for n in names]

    def total(values: dict[str, float]) -> float:
        counter[0] += 1
        return objective(params_from_values(values, start), data, pm_weight, ridge).total

    params = start
    if specs:
        values, _ = coordinate_search(total, specs, sweeps)
        params = params_from_values(values, start)
    if discrete:
        params = _discrete_pass(params, data, pm_weight, ridge, counter)
    return params


def _discrete_pass(
    params: RatingParams, data: FitData, pm_weight: float, ridge: float, counter: list[int]
) -> RatingParams:
    """The two yes/no or few-valued constants: the best of each alternative."""
    best = objective(params, data, pm_weight, ridge).total
    counter[0] += 1
    for cap in MARGIN_CAPS:
        if cap == params.margin_cap:
            continue
        trial = dataclasses.replace(params, margin_cap=cap)
        value = objective(trial, data, pm_weight, ridge).total
        counter[0] += 1
        if value < best:
            best, params = value, trial
    trial = dataclasses.replace(params, spread_rescale=not params.spread_rescale)
    value = objective(trial, data, pm_weight, ridge).total
    counter[0] += 1
    if value < best:
        params = trial
    return params


def fit(
    games: Sequence[RatingGame],
    windows: Windows,
    *,
    pm_weights: Sequence[float] = DEFAULT_PM_WEIGHTS,
    sweeps: int = 4,
    parameters: Sequence[str] | None = None,
    ridge: float = DEFAULT_RIDGE,
    pm_seasons: Sequence[str] = PLUS_MINUS_SEASONS,
) -> FitResult:
    """Fit every constant (or only `parameters`) on the fit window."""
    names = [n for n in NUMERIC_NAMES if parameters is None or n in parameters]
    discrete = parameters is None or any(n in parameters for n in DISCRETE_NAMES)
    fit_seasons = tuple(windows.fit)
    fit_pm = tuple(s for s in pm_seasons if s in fit_seasons)
    validation = frozenset(windows.validation)
    train = tuple(s for s in fit_seasons if s not in validation)
    counter = [0]
    validation_loss: dict[float, float] = {}
    start = STARTING_PARAMS
    chosen = pm_weights[0]
    if len(pm_weights) > 1 and train and validation:
        train_pm = tuple(s for s in fit_pm if s in train)
        holdout = FitData(games, tuple(windows.validation), ())
        for weight in pm_weights:
            candidate = _search(
                games, train, train_pm, weight, ridge, start, names, sweeps, counter, discrete
            )
            validation_loss[weight] = objective(candidate, holdout, 0.0, 0.0).log_loss
        chosen = min(pm_weights, key=lambda w: (validation_loss[w], w))
    final = _search(
        games, fit_seasons, fit_pm, chosen, ridge, start, names, sweeps, counter, discrete
    )
    result = objective(final, FitData(games, fit_seasons, fit_pm), chosen, ridge)
    return FitResult(final, result, chosen, validation_loss, counter[0])


def render_constants(
    result: FitResult,
    windows: Windows,
    *,
    dataset_downloaded: str,
    fitted_on: str,
    report_scores: Mapping[str, object] | None = None,
) -> str:
    """The text of `app/ratings/constants.py`: plain literals, no imports, so
    `app.ratings.params` can read it without a cycle."""
    params = result.params
    body = {
        "weights": {n: params.weights.get(n, 0.0) for n in STAT_NAMES},
        "k": params.k,
        "home_edge": params.home_edge,
        "r0": params.r0,
        "carryover": params.carryover,
        "uncertainty_b": params.uncertainty_b,
        "uncertainty_h": params.uncertainty_h,
        "provisional_seconds": params.provisional_seconds,
        "margin_cap": params.margin_cap,
        "spread_rescale": params.spread_rescale,
        "projection_games": params.projection_games,
    }
    objective_dict = dataclasses.asdict(result.objective)
    lines = [
        '"""The Fanwire Rating\'s fitted constants, written by scripts/ratings_fit.py',
        "(RATINGS-002). Do not edit by hand: refit instead. Plus-minus agreement weight",
        f'chosen on the validation seasons: {result.pm_weight}."""',
        "",
        "FITTED = True",
        f"FIT_WINDOW = {(windows.fit[0], windows.fit[-1])!r}",
        f"VALIDATION_WINDOW = {(windows.validation[0], windows.validation[-1])!r}",
        f"REPORT_WINDOW = {(windows.report[0], windows.report[-1])!r}",
        f"DATASET_DOWNLOADED = {dataset_downloaded!r}",
        f"FITTED_ON = {fitted_on!r}",
        f"PM_WEIGHT = {result.pm_weight!r}",
        f"OBJECTIVE = {pprint.pformat(objective_dict, sort_dicts=False)}",
        f"PARAMS = {pprint.pformat(body, sort_dicts=False)}",
        f"REPORT_SCORES = {pprint.pformat(report_scores, sort_dicts=False)}",
        "",
    ]
    return "\n".join(lines)

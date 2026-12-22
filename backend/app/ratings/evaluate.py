"""The walk-forward evaluator (wiki/CodeContext/Modules/0x0A-ratings.md "The evaluator").

`evaluate(candidate, games, windows)` scores a candidate's forecasts, each made
before its game, over named windows of seasons. A candidate is any object with
a `description` and `walk_forward(games)`: the forecast (P(home wins), or None
for no forecast) before each game, in the games' order, from games earlier in
that order only. `LineupCandidate` (the Fanwire Rating), `EloMov1Candidate` and
`app.ratings.team_model.TeamEloCandidate` are candidates.

Sealed seasons keep a final test window out of every search: a candidate never
sees a sealed season unless the call opens it, and each opening is logged.
"""

from __future__ import annotations

import logging
import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from app.events.service import FinalGame, RatingGame
from app.predictions import metrics
from app.predictions.forecasting.elo import EloMov1
from app.ratings.params import RatingParams
from app.ratings.replay import Replayer

logger = logging.getLogger(__name__)

BOOTSTRAP_RESAMPLES = 2000


class Candidate(Protocol):
    description: str

    def walk_forward(self, games: Sequence[RatingGame]) -> list[float | None]: ...


class SealedSeasonError(ValueError):
    """The windows score a sealed season and the call did not open it."""


def season_range(first: str, last: str) -> tuple[str, ...]:
    """Every season from `first` to `last`, inclusive, as "YYYY-YY"."""
    start, end = int(first[:4]), int(last[:4])
    return tuple(f"{year}-{(year + 1) % 100:02d}" for year in range(start, end + 1))


@dataclass(frozen=True)
class Windows:
    """The seasons a candidate is scored on. `validation` is normally inside
    `fit`. `sealed` seasons may not be scored unless the call opens them."""

    fit: tuple[str, ...]
    validation: tuple[str, ...]
    report: tuple[str, ...]
    sealed: frozenset[str] = frozenset()

    def scored(self) -> frozenset[str]:
        return frozenset(self.fit) | frozenset(self.validation) | frozenset(self.report)


@dataclass(frozen=True)
class Metrics:
    n: int
    log_loss: float | None
    brier: float | None
    accuracy: float | None
    calibration: list[metrics.CalibrationBin]


def _metrics(pairs: Sequence[metrics.Pair]) -> Metrics:
    return Metrics(
        n=len(pairs),
        log_loss=metrics.log_loss(pairs),
        brier=metrics.brier(pairs),
        accuracy=metrics.accuracy(pairs),
        calibration=metrics.calibration(pairs),
    )


@dataclass(frozen=True)
class Comparison:
    """The candidate against a baseline on the report window's shared games:
    mean differences (negative is better) and a paired season-block bootstrap
    interval for the Brier difference."""

    baseline_description: str
    baseline: Metrics
    delta_brier: float
    delta_log_loss: float
    ci_low: float
    ci_high: float
    seasons_better: int
    seasons: int


@dataclass(frozen=True)
class EvaluationReport:
    description: str
    windows: dict[str, Metrics]
    by_season: dict[str, Metrics]
    by_game_type: dict[str, Metrics]
    skipped: int
    comparison: Comparison | None = field(default=None)


def report_scores(lineup: EvaluationReport, elo: EvaluationReport) -> dict[str, object]:
    """The report window's lineup forecast against elo-mov-1, as the plain
    numbers `/ratings/method` publishes (written into constants.py)."""
    report, base = lineup.windows["report"], elo.windows["report"]
    comparison = lineup.comparison

    def of(m: Metrics) -> dict[str, float | None]:
        return {"log_loss": m.log_loss, "brier": m.brier, "accuracy": m.accuracy}

    return {
        "games": report.n,
        "lineup": of(report),
        "elo_mov_1": of(base),
        "delta_brier": None if comparison is None else comparison.delta_brier,
        "ci_low": None if comparison is None else comparison.ci_low,
        "ci_high": None if comparison is None else comparison.ci_high,
    }


def evaluate(
    candidate: Candidate,
    games: Iterable[RatingGame],
    windows: Windows,
    *,
    baseline: Candidate | None = None,
    seed: int = 0,
    open_sealed: bool = False,
    resamples: int = BOOTSTRAP_RESAMPLES,
) -> EvaluationReport:
    scored = windows.scored()
    opened = sorted(scored & windows.sealed)
    if opened:
        if not open_sealed:
            raise SealedSeasonError(f"sealed seasons would be scored: {', '.join(opened)}")
        logger.warning("sealed seasons %s opened for %s", ", ".join(opened), candidate.description)
    last = max(scored)
    visible = [
        g
        for g in sorted(games, key=lambda g: (g.date, g.nba_game_id))
        if g.season <= last and (g.season not in windows.sealed or g.season in scored)
    ]
    forecasts = candidate.walk_forward(visible)
    if len(forecasts) != len(visible):
        raise ValueError("a candidate must return one forecast per game")

    by_season: dict[str, list[metrics.Pair]] = {}
    by_game_type: dict[str, list[metrics.Pair]] = {}
    window_pairs: dict[str, list[metrics.Pair]] = {"fit": [], "validation": [], "report": []}
    in_window = {
        "fit": frozenset(windows.fit),
        "validation": frozenset(windows.validation),
        "report": frozenset(windows.report),
    }
    skipped = 0
    for game, p in zip(visible, forecasts, strict=True):
        if game.season not in scored:
            continue
        if p is None:
            skipped += 1
            continue
        pair = (p, game.home_score > game.away_score)
        by_season.setdefault(game.season, []).append(pair)
        for name, seasons in in_window.items():
            if game.season in seasons:
                window_pairs[name].append(pair)
        if game.season in in_window["report"]:
            by_game_type.setdefault(game.game_type or "unknown", []).append(pair)
    comparison = None
    if baseline is not None:
        comparison = _compare(
            baseline, visible, forecasts, frozenset(windows.report), seed, resamples
        )
    return EvaluationReport(
        description=candidate.description,
        windows={name: _metrics(pairs) for name, pairs in window_pairs.items()},
        by_season={season: _metrics(by_season[season]) for season in sorted(by_season)},
        by_game_type={t: _metrics(pairs) for t, pairs in sorted(by_game_type.items())},
        skipped=skipped,
        comparison=comparison,
    )


def _compare(
    baseline: Candidate,
    games: Sequence[RatingGame],
    candidate_forecasts: Sequence[float | None],
    report: frozenset[str],
    seed: int,
    resamples: int,
) -> Comparison:
    base_forecasts = baseline.walk_forward(games)
    mine: list[metrics.Pair] = []
    theirs: list[metrics.Pair] = []
    per_season: dict[str, list[float]] = {}  # season -> [brier diff sum, log loss diff sum, n]
    for game, p, q in zip(games, candidate_forecasts, base_forecasts, strict=True):
        if game.season not in report or p is None or q is None:
            continue
        won = game.home_score > game.away_score
        mine.append((p, won))
        theirs.append((q, won))
        totals = per_season.setdefault(game.season, [0.0, 0.0, 0])
        totals[0] += metrics.brier([(p, won)]) - metrics.brier([(q, won)])  # type: ignore[operator]
        totals[1] += metrics.log_loss([(p, won)]) - metrics.log_loss([(q, won)])  # type: ignore[operator]
        totals[2] += 1
    seasons = sorted(per_season)
    games_n = sum(per_season[s][2] for s in seasons)
    delta_brier = sum(per_season[s][0] for s in seasons) / games_n
    delta_log_loss = sum(per_season[s][1] for s in seasons) / games_n
    rng = random.Random(seed)
    draws = []
    for _ in range(resamples):
        picked = [per_season[rng.choice(seasons)] for _ in seasons]
        draws.append(sum(t[0] for t in picked) / sum(t[2] for t in picked))
    draws.sort()
    low = draws[int(0.025 * (resamples - 1))]
    high = draws[round(0.975 * (resamples - 1))]
    return Comparison(
        baseline_description=baseline.description,
        baseline=_metrics(theirs),
        delta_brier=delta_brier,
        delta_log_loss=delta_log_loss,
        ci_low=low,
        ci_high=high,
        seasons_better=sum(1 for s in seasons if per_season[s][0] < 0),
        seasons=len(seasons),
    )


class LineupCandidate:
    """The Fanwire Rating: a `Replayer` forecasts each game, then plays it."""

    def __init__(self, params: RatingParams) -> None:
        self.params = params
        self.description = "Fanwire Rating lineup forecast"

    def walk_forward(self, games: Sequence[RatingGame]) -> list[float | None]:
        replayer = Replayer(self.params)
        forecasts: list[float | None] = []
        for game in games:
            forecasts.append(replayer.forecast(game))
            replayer.step(game)
        return forecasts


class EloMov1Candidate:
    """`elo-mov-1` itself, replayed over the same games."""

    description = "elo-mov-1"

    def walk_forward(self, games: Sequence[RatingGame]) -> list[float | None]:
        finals = [
            FinalGame(
                nba_game_id=g.nba_game_id,
                season=g.season,
                date=g.date,
                game_type=g.game_type,
                starts_at=g.date,
                home_team_id=g.home_team_id,
                away_team_id=g.away_team_id,
                home_score=g.home_score,
                away_score=g.away_score,
            )
            for g in games
        ]
        by_id = {r.nba_game_id: r.forecast.home_win_prob for r in EloMov1().replay(finals).games}
        return [by_id.get(g.nba_game_id) for g in games]

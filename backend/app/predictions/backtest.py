"""The walk-forward backtest: a model's historical, out-of-sample record.

`run_backtest` calls `model.replay` once. Each `RatedGame.forecast` is the
forecast the model made from the ratings before that game (PREDICTIONS-007),
so the walk-forward is a filter over the replay, not a second loop: games of
the burn-in seasons and of the live season (after LAST_SCORED_SEASON) are
replayed, so they move the ratings, but never scored. Seasons compare as
"YYYY-YY" text, which sorts in season order inside this century.

Pure: no database. `scripts/predictions_backtest.py` reads the games and
prints `format_report`; it writes nothing.
See wiki/CodeContext/Modules/0x09b-predictions-model.md "Metrics and the backtest".
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from app.predictions import metrics
from app.predictions.forecasting.base import PredictionModel, RatedGame
from app.predictions.metrics import CalibrationBin

if TYPE_CHECKING:
    from app.events.service import FinalGame

# The replay starts with the first season of the stored data ...
REPLAY_FROM_SEASON = "2003-04"
# ... whose first two seasons only settle the ratings ...
BURN_IN_SEASONS = ("2003-04", "2004-05")
# ... and the record is scored from here to the last completed season; the
# live season after it belongs to the live record, never the backtest.
FIRST_SCORED_SEASON = "2005-06"
LAST_SCORED_SEASON = "2025-26"

# by_game_type's order; a type not listed here follows, by name.
GAME_TYPE_ORDER = ("regular", "cup-final", "play-in", "playoffs")
# The key for a game stored without a game_type.
UNKNOWN_GAME_TYPE = "unknown"


class BacktestModel(PredictionModel, Protocol):
    """A `PredictionModel` that also reports its parameters."""

    def params(self) -> Mapping[str, object]: ...


@dataclass(frozen=True)
class ScoreBlock:
    """The metrics over one set of scored games (None when it is empty)."""

    games: int
    accuracy: float | None
    brier: float | None
    log_loss: float | None
    home_win_rate: float | None
    baseline_brier: float | None
    margin_mae: float | None
    calibration: Sequence[CalibrationBin]


@dataclass(frozen=True)
class NewFranchise:
    """A team first seen after REPLAY_FROM_SEASON, and that first game."""

    team_id: int
    nba_game_id: int
    season: str


@dataclass(frozen=True)
class BacktestReport:
    model_key: str
    games_replayed: int
    first_season: str
    last_season: str
    overall: ScoreBlock
    by_game_type: Mapping[str, ScoreBlock]
    by_season: Mapping[str, ScoreBlock]
    new_franchises: Sequence[NewFranchise]
    params: Mapping[str, object]


def _is_scored(game: RatedGame) -> bool:
    return FIRST_SCORED_SEASON <= game.season <= LAST_SCORED_SEASON


def _score(games: Sequence[RatedGame]) -> ScoreBlock:
    pairs = [(g.forecast.home_win_prob, g.home_score > g.away_score) for g in games]
    margins = [(g.forecast.expected_margin, float(g.home_score - g.away_score)) for g in games]
    home_rate = metrics.home_win_rate(pairs)
    return ScoreBlock(
        games=len(games),
        accuracy=metrics.accuracy(pairs),
        brier=metrics.brier(pairs),
        log_loss=metrics.log_loss(pairs),
        home_win_rate=home_rate,
        baseline_brier=None if home_rate is None else home_rate * (1 - home_rate),
        margin_mae=metrics.mean_absolute_error(margins),
        calibration=metrics.calibration(pairs),
    )


def _game_type_rank(game_type: str) -> tuple[int, str]:
    if game_type in GAME_TYPE_ORDER:
        return GAME_TYPE_ORDER.index(game_type), game_type
    return len(GAME_TYPE_ORDER), game_type


def _new_franchises(games: Sequence[RatedGame]) -> list[NewFranchise]:
    seen: set[int] = set()
    found = []
    for game in games:
        for team_id in (game.home_team_id, game.away_team_id):
            if team_id in seen:
                continue
            seen.add(team_id)
            if game.season > REPLAY_FROM_SEASON:
                found.append(NewFranchise(team_id, game.nba_game_id, game.season))
    return found


def run_backtest(model: BacktestModel, final_games: Iterable[FinalGame]) -> BacktestReport:
    """Replay every game once and score the forecasts of the scored seasons."""
    replayed = model.replay(final_games).games
    scored = [game for game in replayed if _is_scored(game)]

    by_type: dict[str, list[RatedGame]] = {}
    by_season: dict[str, list[RatedGame]] = {}
    for game in scored:
        by_type.setdefault(game.game_type or UNKNOWN_GAME_TYPE, []).append(game)
        by_season.setdefault(game.season, []).append(game)

    return BacktestReport(
        model_key=model.key,
        games_replayed=len(replayed),
        first_season=FIRST_SCORED_SEASON,
        last_season=LAST_SCORED_SEASON,
        overall=_score(scored),
        by_game_type={key: _score(by_type[key]) for key in sorted(by_type, key=_game_type_rank)},
        by_season={season: _score(by_season[season]) for season in sorted(by_season)},
        new_franchises=_new_franchises(replayed),
        params=dict(model.params()),
    )


# --- The printed report ---------------------------------------------------------

_BLANK = "-"


def _fixed(value: float | None, places: int) -> str:
    return _BLANK if value is None else f"{value:.{places}f}"


def _percent(value: float | None) -> str:
    return _BLANK if value is None else f"{value * 100:.1f}%"


def _row(label: str, block: ScoreBlock) -> str:
    return (
        f"  {label:<10} {block.games:>7,}"
        f"  accuracy {_percent(block.accuracy):>6}"
        f"  brier {_fixed(block.brier, 4)}"
        f"  log loss {_fixed(block.log_loss, 4)}"
        f"  margin MAE {_fixed(block.margin_mae, 2)}"
    )


def _calibration_row(bin_: CalibrationBin) -> str:
    mean = "" if bin_.n == 0 else _fixed(bin_.mean_forecast, 4)
    observed = "" if bin_.n == 0 else _fixed(bin_.observed, 4)
    return f"  {bin_.low:.2f}-{bin_.high:.2f}  {bin_.n:>7,}  {mean:>13}  {observed:>8}".rstrip()


def format_report(report: BacktestReport) -> str:
    """The report as text: header, new franchises, overall, by game type, by
    season and calibration, in that order."""
    overall = report.overall
    lines = [
        (
            f"backtest {report.model_key}: {report.games_replayed:,} games replayed"
            f" from {REPLAY_FROM_SEASON}, scored {report.first_season} to {report.last_season}"
        ),
        "",
        "new franchises (started at 1300):",
    ]
    lines += [
        f"  team {franchise.team_id}  first game {franchise.nba_game_id}  {franchise.season}"
        for franchise in report.new_franchises
    ] or ["  none"]
    lines += [
        "",
        "overall",
        f"  games       {overall.games:,}",
        f"  accuracy    {_percent(overall.accuracy)}",
        (
            f"  brier       {_fixed(overall.brier, 4)}"
            f"  (coin flip 0.2500, home-win baseline {_fixed(overall.baseline_brier, 4)})"
        ),
        f"  log loss    {_fixed(overall.log_loss, 4)}",
        f"  margin MAE  {_fixed(overall.margin_mae, 2)}",
        "",
        "by game type",
    ]
    lines += [_row(game_type, block) for game_type, block in report.by_game_type.items()]
    lines += ["", "by season"]
    lines += [_row(season, block) for season, block in report.by_season.items()]
    lines += ["", "calibration", f"  {'range':<9}  {'n':>7}  {'mean forecast':>13}  observed"]
    lines += [_calibration_row(bin_) for bin_ in overall.calibration]
    return "\n".join(lines)

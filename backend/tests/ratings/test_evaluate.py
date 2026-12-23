"""The walk-forward evaluator (RATINGS-002): `evaluate(candidate, games, windows)`."""

from __future__ import annotations

import logging
import math
import random

import pytest

from app.events.service import RatingGame
from app.ratings.evaluate import (
    EloMov1Candidate,
    LineupCandidate,
    SealedSeasonError,
    Windows,
    evaluate,
    season_range,
)
from app.ratings.params import STARTING_PARAMS
from app.ratings.replay import Replayer
from tests.ratings.support import five, game


def _season(number: int) -> str:
    return f"{2000 + number}-{(1 + 2000 + number) % 100:02d}"


def _games(seasons: int = 6, per_season: int = 20, game_type: str = "regular") -> list[RatingGame]:
    """Home wins on every game whose index is not a multiple of 5: 16 of 20."""
    games = []
    for s in range(seasons):
        for n in range(per_season):
            won = n % 5 != 0
            games.append(
                game(
                    s * 1000 + n + 1,
                    (10, five(10, 100, fga=20)),
                    (20, five(20, 200, fga=20)),
                    scores=(100, 90) if won else (90, 100),
                    season=_season(s),
                    game_type=game_type if n % 2 == 0 else "playoffs",
                )
            )
    return games


class Fixed:
    """A candidate that forecasts `p` for every game."""

    def __init__(self, p: float | None, description: str = "fixed") -> None:
        self.p, self.description = p, description

    def walk_forward(self, games):
        return [self.p for _ in games]


class Oracle:
    """Forecasts 0.8 for a home win and 0.2 for a loss (it peeks; a toy)."""

    description = "oracle"

    def walk_forward(self, games):
        return [0.8 if g.home_score > g.away_score else 0.2 for g in games]


WINDOWS = Windows(
    fit=season_range("2000-01", "2001-02"),
    validation=season_range("2001-02", "2001-02"),
    report=season_range("2002-03", "2005-06"),
)


def test_season_range_is_inclusive_and_in_season_order():
    assert season_range("1998-99", "2001-02") == ("1998-99", "1999-00", "2000-01", "2001-02")


def test_the_report_window_metrics_are_the_hand_worked_ones():
    report = evaluate(Fixed(0.6), _games(), WINDOWS)
    overall = report.windows["report"]
    # 4 report seasons x 20 games, 16 home wins in 20: wins 0.4^2=0.16, losses 0.6^2=0.36
    assert overall.n == 80
    assert overall.brier == pytest.approx((16 * 0.16 + 4 * 0.36) / 20)
    assert overall.accuracy == pytest.approx(0.8)
    assert overall.log_loss == pytest.approx(-(0.8 * math.log(0.6) + 0.2 * math.log(0.4)))
    assert [b.n for b in overall.calibration if b.n] == [80]


def test_metrics_are_given_per_window_season_and_game_type():
    report = evaluate(Fixed(0.6), _games(), WINDOWS)
    assert set(report.windows) == {"fit", "validation", "report"}
    assert report.windows["fit"].n == 40
    assert report.windows["validation"].n == 20
    assert sorted(report.by_season) == list(
        season_range("2000-01", "2001-02") + season_range("2002-03", "2005-06")
    )
    assert all(m.n == 20 for m in report.by_season.values())
    assert set(report.by_game_type) == {"regular", "playoffs"}
    assert sum(m.n for m in report.by_game_type.values()) == 80  # the report window


def test_a_game_with_no_forecast_is_skipped_and_counted():
    report = evaluate(Fixed(None), _games(), WINDOWS)
    assert report.windows["report"].n == 0
    assert report.skipped == 80 + 40  # report games plus fit games


def test_the_comparison_with_a_baseline_is_a_paired_season_block_bootstrap():
    report = evaluate(Oracle(), _games(), WINDOWS, baseline=Fixed(0.5), seed=1)
    cmp = report.comparison
    assert cmp is not None
    # oracle Brier per game 0.04; the coin's 0.25; every season identical
    assert cmp.delta_brier == pytest.approx(0.04 - 0.25)
    assert cmp.ci_low == pytest.approx(-0.21) and cmp.ci_high == pytest.approx(-0.21)
    assert cmp.seasons_better == cmp.seasons == 4
    assert cmp.baseline_description == "fixed"
    assert cmp.delta_log_loss < 0


def test_the_bootstrap_interval_is_deterministic_for_a_seed():
    rng = random.Random(5)

    class Noisy:
        description = "noisy"

        def walk_forward(self, games):
            return [min(0.95, max(0.05, 0.5 + rng.uniform(-0.3, 0.3))) for _ in games]

    games = _games()
    noisy = Noisy().walk_forward(games)

    class Replay:
        description = "replay"

        def walk_forward(self, games):
            return list(noisy)

    first = evaluate(Replay(), games, WINDOWS, baseline=Fixed(0.5), seed=9)
    second = evaluate(Replay(), games, WINDOWS, baseline=Fixed(0.5), seed=9)
    assert first == second
    assert first.comparison.ci_low <= first.comparison.delta_brier <= first.comparison.ci_high


class Recording(Fixed):
    def walk_forward(self, games):
        self.seen = [g.season for g in games]
        return super().walk_forward(games)


def test_the_candidate_never_sees_games_after_the_last_scored_season():
    recorder = Recording(0.6)
    evaluate(recorder, _games(seasons=8), WINDOWS)
    assert max(recorder.seen) == "2005-06"


def test_scoring_a_sealed_season_raises_unless_it_is_opened_and_the_opening_is_logged(
    caplog, monkeypatch
):
    # Alembic's fileConfig, run by an earlier migration test, disables existing loggers.
    monkeypatch.setattr(logging.getLogger("app.ratings.evaluate"), "disabled", False)
    sealed = Windows(
        fit=WINDOWS.fit,
        validation=WINDOWS.validation,
        report=WINDOWS.report,
        sealed=frozenset({"2005-06"}),
    )
    with pytest.raises(SealedSeasonError):
        evaluate(Fixed(0.6), _games(), sealed)
    with caplog.at_level(logging.WARNING, logger="app.ratings.evaluate"):
        report = evaluate(Fixed(0.6, "finalist 7"), _games(), sealed, open_sealed=True)
    assert report.windows["report"].n == 80
    assert any(
        "finalist 7" in r.getMessage() and "2005-06" in r.getMessage() for r in caplog.records
    )


def test_a_sealed_season_the_windows_do_not_score_is_never_shown_to_the_candidate():
    sealed = Windows(
        fit=WINDOWS.fit,
        validation=WINDOWS.validation,
        report=season_range("2002-03", "2003-04"),
        sealed=frozenset({"2005-06"}),
    )
    recorder = Recording(0.6)
    evaluate(recorder, _games(), sealed)
    assert "2005-06" not in recorder.seen
    assert "2004-05" not in recorder.seen


def test_the_lineup_candidate_forecasts_before_each_game_exactly_as_a_replayer_does():
    games = _games(seasons=2)
    forecasts = LineupCandidate(STARTING_PARAMS).walk_forward(games)
    replayer, expected = Replayer(STARTING_PARAMS), []
    for g in games:
        expected.append(replayer.forecast(g))
        replayer.step(g)
    assert forecasts == expected
    assert forecasts[0] is None and forecasts[-1] is not None


def test_elo_mov_1_as_a_candidate_matches_the_production_model():
    from app.events.service import FinalGame
    from app.predictions.forecasting.elo import EloMov1

    games = _games(seasons=2)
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
    expected = [r.forecast.home_win_prob for r in EloMov1().replay(finals).games]
    assert EloMov1Candidate().walk_forward(games) == pytest.approx(expected)

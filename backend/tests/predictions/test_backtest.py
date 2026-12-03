"""PREDICTIONS-008: app.predictions.backtest, the walk-forward backtest, its
report text, the model registry and the CLI's argument check.

`run_backtest(model, final_games)` is pure: it calls `model.replay` once and
scores each `RatedGame.forecast` whose season is in 2005-06..2025-26. The
games are `app.events.service.FinalGame` dataclasses built directly here: no
database. The end-to-end run of the script is
tests/predictions/test_predictions_backtest_script.py.

Names this file fixes where the contract leaves them open:
  - `backtest.ScoreBlock`, a frozen dataclass with the fields `games`,
    `accuracy`, `brier`, `log_loss`, `home_win_rate`, `baseline_brier`,
    `margin_mae`, `calibration` (the 9 `metrics.CalibrationBin`s);
  - `backtest.NewFranchise`, a frozen dataclass `team_id`, `nba_game_id`,
    `season`; `BacktestReport.new_franchises` is a sequence of them.
"""

from __future__ import annotations

import ast
import dataclasses
import re
import sys
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.dependencies import get_settings
from app.events.service import FinalGame, UpcomingGame
from app.predictions import backtest, metrics
from app.predictions.backtest import (
    BURN_IN_SEASONS,
    FIRST_SCORED_SEASON,
    LAST_SCORED_SEASON,
    REPLAY_FROM_SEASON,
    BacktestReport,
    NewFranchise,
    ScoreBlock,
    format_report,
    run_backtest,
)
from app.predictions.forecasting.base import Forecast, PredictionModel, RatedGame, Ratings
from app.predictions.forecasting.elo import EloMov1
from app.predictions.forecasting.registry import MODELS
from app.predictions.metrics import CalibrationBin

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from scripts import predictions_backtest

SCRIPT = BACKEND_ROOT / "scripts" / "predictions_backtest.py"

# Team ids (teams.id), arbitrary. E is first seen in 2004-05.
A, B, C, E = 11, 12, 13, 15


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


class FixedForecasts:
    """A stub `PredictionModel`: each game's forecast is fixed in advance
    (home_win_prob, expected_margin), whatever came before it."""

    key: str = "stub-fixed"

    def __init__(self, forecasts: Mapping[int, tuple[float, float]]) -> None:
        self.forecasts = forecasts
        self.replays = 0

    def params(self) -> dict[str, object]:
        return {"fixed": True}

    def replay(self, final_games: Iterable[FinalGame]) -> Ratings:
        self.replays += 1
        games = sorted(final_games, key=lambda g: (g.date, g.nba_game_id))
        rated = []
        for game in games:
            prob, margin = self.forecasts[game.nba_game_id]
            rated.append(
                RatedGame(
                    nba_game_id=game.nba_game_id,
                    season=game.season,
                    game_type=game.game_type,
                    home_team_id=game.home_team_id,
                    away_team_id=game.away_team_id,
                    home_score=game.home_score,
                    away_score=game.away_score,
                    home_before=1500.0,
                    home_after=1500.0,
                    away_before=1500.0,
                    away_after=1500.0,
                    forecast=Forecast(
                        home_win_prob=prob,
                        expected_margin=margin,
                        expected_total=None,
                        inputs={},
                    ),
                )
            )
        return Ratings(
            first_season=games[0].season if games else None,
            teams={},
            games=tuple(rated),
            last_nba_game_id=games[-1].nba_game_id if games else None,
        )

    def predict(self, game: UpcomingGame, ratings: Ratings) -> Forecast:
        raise NotImplementedError("the backtest never predicts")


# The stub's games. Burn-in and live games carry forecasts that would move
# every total if they were counted.
STUB_GAMES = [
    final(100, "2003-04", datetime(2003, 11, 1), A, B, 100, 90),
    final(200, "2004-05", datetime(2004, 11, 1), E, A, 90, 100),
    final(301, "2005-06", datetime(2005, 11, 1), A, B, 110, 100),
    final(302, "2005-06", datetime(2005, 11, 2), B, A, 101, 100),
    final(303, "2025-26", datetime(2025, 11, 1), A, E, 95, 100),
    final(304, "2025-26", datetime(2026, 5, 1), E, B, 90, 96, game_type="playoffs"),
    final(400, "2026-27", datetime(2026, 11, 1), A, B, 110, 100),
]
STUB_FORECASTS = {
    100: (0.5, 0.0),
    200: (0.99, 17.0),  # burn-in: home lost at 0.99
    301: (0.8, 3.5),  # home won 110-100
    302: (0.3, -2.0),  # home won 101-100
    303: (0.5, 0.0),  # home lost 95-100
    304: (0.6, 2.0),  # home lost 90-96, playoffs
    400: (0.01, -9.0),  # 2026-27: home won at 0.01
}


@pytest.fixture()
def stub_report() -> tuple[FixedForecasts, BacktestReport]:
    model = FixedForecasts(STUB_FORECASTS)
    return model, run_backtest(model, STUB_GAMES)


def test_the_stub_satisfies_the_protocol():
    model: PredictionModel = FixedForecasts(STUB_FORECASTS)
    assert isinstance(model, PredictionModel)


# --- the constants -------------------------------------------------------------


def test_the_season_constants():
    assert REPLAY_FROM_SEASON == "2003-04"
    assert BURN_IN_SEASONS == ("2003-04", "2004-05")
    assert FIRST_SCORED_SEASON == "2005-06"
    assert LAST_SCORED_SEASON == "2025-26"


# --- run_backtest with a stub: hand-computed totals ----------------------------


def test_run_backtest_replays_once_and_reports_the_model(stub_report):
    model, report = stub_report
    assert model.replays == 1
    assert report.model_key == "stub-fixed"
    assert report.params == {"fixed": True}
    assert report.games_replayed == 7


def test_stub_overall_totals(stub_report):
    _, report = stub_report
    overall = report.overall
    assert isinstance(overall, ScoreBlock)
    # scored: 301, 302, 303, 304 -> pairs (0.8, T), (0.3, T), (0.5, F), (0.6, F)
    assert overall.games == 4
    # (1 + 0 + 0.5 + 0) / 4
    assert overall.accuracy == _approx(0.375)
    # (0.04 + 0.49 + 0.25 + 0.36) / 4
    assert overall.brier == _approx(0.285)
    # (0.2231 + 1.2040 + 0.6931 + 0.9163) / 4
    assert overall.log_loss == _approx(0.7591)
    assert overall.home_win_rate == _approx(0.5)
    # h (1 - h) = 0.5 * 0.5
    assert overall.baseline_brier == _approx(0.25)
    # expected margin against home - away:
    # (|3.5 - 10| + |-2 - 1| + |0 - -5| + |2 - -6|) / 4 = (6.5 + 3 + 5 + 8) / 4
    assert overall.margin_mae == _approx(5.625)


def test_stub_overall_calibration(stub_report):
    _, report = stub_report
    pairs = [(0.8, True), (0.3, True), (0.5, False), (0.6, False)]
    calibration = list(report.overall.calibration)
    assert len(calibration) == 9
    assert [b.as_json() for b in calibration] == [b.as_json() for b in metrics.calibration(pairs)]
    # q: 0.5 -> bin 0, 0.6 -> bin 2, 0.7 (away) -> bin 4, 0.8 -> bin 6
    assert [b.n for b in calibration] == [1, 0, 1, 0, 1, 0, 1, 0, 0]


def test_stub_by_game_type_holds_only_the_types_present(stub_report):
    _, report = stub_report
    assert set(report.by_game_type) == {"regular", "playoffs"}
    regular = report.by_game_type["regular"]
    assert regular.games == 3
    # (0.04 + 0.49 + 0.25) / 3
    assert regular.brier == _approx(0.26)
    # (1 + 0 + 0.5) / 3
    assert regular.accuracy == _approx(0.5)
    playoffs = report.by_game_type["playoffs"]
    assert playoffs.games == 1
    assert playoffs.brier == _approx(0.36)
    assert playoffs.accuracy == _approx(0.0)
    assert playoffs.margin_mae == _approx(8.0)


def test_stub_by_season_is_the_scored_seasons_ascending(stub_report):
    _, report = stub_report
    assert list(report.by_season) == ["2005-06", "2025-26"]
    first = report.by_season["2005-06"]
    assert first.games == 2
    # (0.04 + 0.49) / 2
    assert first.brier == _approx(0.265)
    assert first.home_win_rate == _approx(1.0)
    assert first.baseline_brier == _approx(0.0)
    last = report.by_season["2025-26"]
    assert last.games == 2
    # (0.25 + 0.36) / 2
    assert last.brier == _approx(0.305)


def test_stub_new_franchises(stub_report):
    _, report = stub_report
    assert list(report.new_franchises) == [
        NewFranchise(team_id=E, nba_game_id=200, season="2004-05")
    ]


def test_the_report_and_score_block_are_frozen(stub_report):
    _, report = stub_report
    with pytest.raises(dataclasses.FrozenInstanceError):
        report.games_replayed = 0  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        report.overall.games = 0  # type: ignore[misc]


def test_nothing_in_range_scores_no_games():
    burn_in_only = [g for g in STUB_GAMES if g.season in BURN_IN_SEASONS]
    report = run_backtest(FixedForecasts(STUB_FORECASTS), burn_in_only)
    assert report.games_replayed == 2
    assert report.overall.games == 0
    assert report.overall.accuracy is None
    assert report.overall.brier is None
    assert report.overall.margin_mae is None
    assert [b.n for b in report.overall.calibration] == [0] * 9
    assert dict(report.by_game_type) == {}
    assert dict(report.by_season) == {}


# --- run_backtest with EloMov1: the walk-forward filter ------------------------


def _elo_games() -> list[FinalGame]:
    start = datetime(2003, 11, 1)
    day = timedelta(days=1)
    return [
        final(1, "2003-04", start, A, B, 100, 90),
        final(2, "2003-04", start + day, B, C, 104, 99),
        final(3, "2004-05", datetime(2004, 11, 1), C, A, 98, 101),
        final(4, "2004-05", datetime(2004, 11, 2), E, B, 95, 107),  # E's first game
        final(5, "2005-06", datetime(2005, 11, 1), A, E, 112, 100),
        final(6, "2005-06", datetime(2005, 11, 2), B, C, 99, 102),
        final(7, "2005-06", datetime(2006, 4, 20), E, C, 101, 97, game_type="playoffs"),
        final(8, "2025-26", datetime(2025, 11, 1), C, A, 108, 103),
        final(9, "2026-27", datetime(2026, 11, 1), A, B, 120, 100),
    ]


def _in_range(rated: RatedGame) -> bool:
    return FIRST_SCORED_SEASON <= rated.season <= LAST_SCORED_SEASON


def test_burn_in_and_live_games_are_replayed_but_not_scored():
    report = run_backtest(EloMov1(), _elo_games())
    assert report.model_key == "elo-mov-1"
    assert report.params == EloMov1().params()
    assert report.games_replayed == 9
    # games 5, 6, 7 (2005-06) and 8 (2025-26); not 1-4 (burn-in) nor 9 (2026-27)
    assert report.overall.games == 4
    assert list(report.by_season) == ["2005-06", "2025-26"]
    assert sum(block.games for block in report.by_season.values()) == 4
    assert set(report.by_game_type) == {"regular", "playoffs"}
    assert report.by_game_type["regular"].games == 3
    assert report.by_game_type["playoffs"].games == 1


def test_overall_metrics_match_the_metrics_over_the_in_range_forecasts():
    games = _elo_games()
    scored = [g for g in EloMov1().replay(games).games if _in_range(g)]
    assert [g.nba_game_id for g in scored] == [5, 6, 7, 8]
    pairs = [(g.forecast.home_win_prob, g.home_score > g.away_score) for g in scored]
    margins = [(g.forecast.expected_margin, g.home_score - g.away_score) for g in scored]

    overall = run_backtest(EloMov1(), games).overall

    assert overall.brier == pytest.approx(metrics.brier(pairs))
    assert overall.accuracy == pytest.approx(metrics.accuracy(pairs))
    assert overall.log_loss == pytest.approx(metrics.log_loss(pairs))
    assert overall.home_win_rate == pytest.approx(metrics.home_win_rate(pairs))
    assert overall.margin_mae == pytest.approx(metrics.mean_absolute_error(margins))
    assert [b.as_json() for b in overall.calibration] == [
        b.as_json() for b in metrics.calibration(pairs)
    ]


def test_a_team_first_seen_in_2004_05_is_a_new_franchise():
    report = run_backtest(EloMov1(), _elo_games())
    assert list(report.new_franchises) == [NewFranchise(team_id=E, nba_game_id=4, season="2004-05")]


# --- format_report -------------------------------------------------------------


def _bin(low: float, high: float, n: int, mean: float | None, observed: float | None):
    return CalibrationBin(low=low, high=high, n=n, mean_forecast=mean, observed=observed)


EDGES = [
    (0.50, 0.55),
    (0.55, 0.60),
    (0.60, 0.65),
    (0.65, 0.70),
    (0.70, 0.75),
    (0.75, 0.80),
    (0.80, 0.85),
    (0.85, 0.90),
    (0.90, 1.00),
]
# Every bin filled except 0.65-0.70 and 0.90-1.00.
CALIBRATION = [
    _bin(low, high, 0, None, None)
    if (low, high) in {(0.65, 0.70), (0.90, 1.00)}
    else _bin(low, high, 1000 + i, low + 0.0234, low + 0.0111)
    for i, (low, high) in enumerate(EDGES)
]


def _block(games: int, brier: float) -> ScoreBlock:
    return ScoreBlock(
        games=games,
        accuracy=0.65432,
        brier=brier,
        log_loss=0.612345,
        home_win_rate=0.58,
        baseline_brier=0.2436,
        margin_mae=11.876,
        calibration=CALIBRATION,
    )


HAND_REPORT = BacktestReport(
    model_key="elo-mov-1",
    games_replayed=31234,
    first_season="2005-06",
    last_season="2025-26",
    overall=_block(25987, 0.212345),
    by_game_type={"regular": _block(24321, 0.2101), "playoffs": _block(1666, 0.2299)},
    by_season={"2005-06": _block(1230, 0.2201), "2025-26": _block(1225, 0.2088)},
    new_franchises=[NewFranchise(team_id=4321, nba_game_id=20400017, season="2004-05")],
    params=EloMov1().params(),
)

HEADINGS = [
    "new franchises (started at 1300):",
    "overall",
    "by game type",
    "by season",
    "calibration",
]


def _sections(text: str) -> tuple[str, dict[str, list[str]]]:
    """The header line and each heading's block (from its line up to the
    next heading's), asserting the headings appear once each, in order."""
    lines = text.splitlines()
    starts = []
    for heading in HEADINGS:
        found = [i for i, line in enumerate(lines) if i > 0 and line.strip().startswith(heading)]
        assert found, f"heading {heading!r} missing from:\n{text}"
        starts.append(found[0])
    assert starts == sorted(starts), f"headings out of order:\n{text}"
    ends = starts[1:] + [len(lines)]
    blocks = {h: lines[s:e] for h, s, e in zip(HEADINGS, starts, ends, strict=True)}
    return lines[0], blocks


def _has_int(text: str, value: int) -> bool:
    return str(value) in text or f"{value:,}" in text


def _has_number(text: str, literal: str) -> bool:
    return re.search(rf"(?<![\d.]){re.escape(literal)}(?!\d)", text) is not None


def test_format_report_header_line():
    header, _ = _sections(format_report(HAND_REPORT))
    assert "elo-mov-1" in header
    assert _has_int(header, 31234)
    assert REPLAY_FROM_SEASON in header
    assert "2005-06" in header
    assert "2025-26" in header


def test_format_report_new_franchises():
    _, blocks = _sections(format_report(HAND_REPORT))
    block = "\n".join(blocks["new franchises (started at 1300):"])
    assert "4321" in block
    assert "20400017" in block
    assert "2004-05" in block


def test_format_report_overall_number_formats():
    _, blocks = _sections(format_report(HAND_REPORT))
    block = "\n".join(blocks["overall"])
    assert _has_int(block, 25987)
    # accuracy as a percent, one decimal
    assert re.search(r"(?<![\d.])65\.4\s?%", block), block
    # Brier to 4 places beside the coin flip and the home-win-rate baseline
    assert any(
        _has_number(line, "0.2123") and "coin flip 0.2500" in line and _has_number(line, "0.2436")
        for line in blocks["overall"]
    ), block
    # log loss to 4 places
    assert _has_number(block, "0.6123"), block
    # margin MAE to 2 places
    assert _has_number(block, "11.88"), block


def test_format_report_by_game_type_and_by_season_rows():
    _, blocks = _sections(format_report(HAND_REPORT))
    types = blocks["by game type"][1:]
    assert any(line.strip().startswith("regular") for line in types)
    assert any(line.strip().startswith("playoffs") for line in types)
    assert not any("cup-final" in line or "play-in" in line for line in types)

    seasons = [line.strip() for line in blocks["by season"][1:] if line.strip()]
    season_rows = [line for line in seasons if re.match(r"\d{4}-\d{2}", line)]
    assert [row[:7] for row in season_rows] == ["2005-06", "2025-26"]
    assert _has_number(season_rows[0], "0.2201")
    assert _has_number(season_rows[1], "0.2088")


def test_format_report_has_nine_calibration_rows():
    _, blocks = _sections(format_report(HAND_REPORT))
    rows = [line.strip() for line in blocks["calibration"][1:]]
    bin_rows = [row for row in rows if re.match(r"0\.\d\d", row)]
    assert len(bin_rows) == 9, "\n".join(rows)
    for row, (low, high), bin_ in zip(bin_rows, EDGES, CALIBRATION, strict=True):
        assert row.startswith(f"{low:.2f}")
        assert f"{high:.2f}" in row
        numbers = re.findall(r"\d+(?:\.\d+)?", row)
        if bin_.n == 0:
            # n = 0: mean forecast and observed are blank
            assert numbers == [f"{low:.2f}", f"{high:.2f}", "0"], row
        else:
            assert str(bin_.n) in numbers or f"{bin_.n:,}" in row, row
            assert len(numbers) >= 5, row


# --- the registry and the CLI --------------------------------------------------


def test_the_registry_maps_the_key_to_the_class():
    assert MODELS == {"elo-mov-1": EloMov1}


def test_backtest_module_exposes_run_backtest_and_format_report():
    assert backtest.run_backtest is run_backtest
    assert backtest.format_report is format_report


def test_an_unknown_model_exits_2_listing_the_known_keys(monkeypatch, capsys):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://unused:unused@127.0.0.1:1/unused")
    get_settings.cache_clear()
    try:
        try:
            code = predictions_backtest.main(["--model", "elo-mov-9"])
        except SystemExit as exc:
            code = exc.code
    finally:
        get_settings.cache_clear()

    assert code == 2
    captured = capsys.readouterr()
    assert "elo-mov-1" in captured.out + captured.err


def test_the_script_does_not_import_the_events_models():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
            imported.update(f"{node.module}.{alias.name}" for alias in node.names)
        elif isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
    assert "app.events.models" not in imported
    assert "app.events.service.final_games" in imported or "app.events.service" in imported

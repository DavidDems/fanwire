---
type: reference
---

# 0x09b — Predictions: the model, its backtest and live forecasts

**Agent-facing.** Current-state only. Part of [[0x09-predictions]], which holds the package, the routes, picks, settlement and the batch. The rules this model honours are [[wiki/GeneralContext/Decisions/0039-our-prediction-disclosure-and-immutability|ADR 0039]] (disclosure, no change after tip-off) and [[wiki/GeneralContext/Decisions/0040-predictions-track-answers|ADR 0040]] items 8–11.

## The model: `elo-mov-1` (`PREDICTIONS-007`)

`app/predictions/forecasting/` is pure computation, no database. `base.py` holds the frozen `Forecast`, `TeamRating`, `RatedGame` and `Ratings`, and the `@runtime_checkable` Strategy `PredictionModel` (`key`, `replay(final_games) -> Ratings`, `predict(game, ratings) -> Forecast`) over `app.events.service`'s `FinalGame` and `UpcomingGame`. `elo.py` holds `EloMov1` and the pure functions it shares with `scripts/elo_538_check.py`: `win_probability`, `mov_multiplier`, `home_rating_change`, `expected_margin`, `season_carryover`.

| Constant | Value | Source |
|---|---|---|
| `K` | 20 | 538, "How We Calculate NBA Elo Ratings" (2015) |
| `HOME_ADVANTAGE` | 100 | 538 (2015) |
| `START_RATING` | 1500 | ours: data starts 2003-04; burn-in absorbs it |
| `NEW_FRANCHISE_RATING` | 1300 | 538 (2015) |
| `SEASON_CARRYOVER`, `SEASON_MEAN` | 0.75, 1505 | 538 (2015) |
| `MARGIN_DIVISOR` | 28.6 | derived: 100 Elo ≈ 3.5 points |
| `NEUTRAL_GAME_TYPES` | `{"cup-final"}` | ours (v1) |
| MOV multiplier | `(margin + 3) ** 0.8 / (7.5 + 0.006 × winner_diff)` | DiPerna (2023) restating 538's footnote; **unverified** |

- `p_home = 1 / (1 + 10 ** (-(R_home + H - R_away) / 400))`; the home team gains `K × M × (S - p_home)` and the away team loses exactly that (zero-sum). `winner_diff` includes `H`.
- **Start:** a team first seen in the first replayed season starts at 1500; one first seen later (Charlotte, 2004-05) at 1300. **Carryover** applies before a team's first game of a new season. `H` is 0 on a neutral floor.
- `replay` sorts by (`date`, `nba_game_id`), skips 0-0 games and raises `ValueError` on a scored tie. Each `RatedGame.forecast` is what `predict` returns from the ratings before it: walk-forward and live share one path. `inputs` holds `home_rating`, `away_rating` (after carryover, 4 places), `home_advantage`, `home_last_game`, `away_last_game`, `last_game`. `expected_total` is null. 30,000 games replay in about 0.2 s.
- **The margin formula is unverified** (`MOV_FORMULA_VERIFIED = False`, [[wiki/GeneralContext/Decisions/0040-predictions-track-answers|ADR 0040]] item 8): 538's `nbaallelo.csv` was not on hand on 2026-12-03, so no match rate is measured. `python scripts/elo_538_check.py <path to nbaallelo.csv>` from `backend/` replays each 2004–2015 row from its own `elo_i` and prints the sha256, the `elo_n` match rate within 0.1, the forecast match within 0.001 and the carryover check; it exits 0 at 99.0 % or more. Only a 0 exit may set the flag true.


## Metrics and the backtest (`PREDICTIONS-008`)

**`app/predictions/metrics.py`** is model-agnostic and pure, over `(home_win_prob, home_won)` pairs; each function returns None for no pairs. The backtest, the stored backtest row and the live record all score through it.

- `accuracy`: 1 when the side above 0.5 won, 0 when it lost, 0.5 at exactly 0.5 (not the boards' ghost pick, which takes home).
- `brier`: mean of `(p - y)²`; printed beside the coin flip (0.25) and the home-win-rate baseline `h(1 - h)`, which is not stored.
- `log_loss`: mean of `-(y ln p + (1 - y) ln(1 - p))`, natural log, `p` clipped to `[1e-15, 1 - 1e-15]`.
- `calibration`: always 9 `CalibrationBin`s (`low`, `high`, `n`, `mean_forecast`, `observed`; `as_json()` is the stored shape): 0.50–0.55, …, 0.85–0.90, then 0.90–1.00 closed at 1.0. Each game counts once on the favourite's side, `q = max(p, 1 - p)` rounded to 4 places (the stored `numeric(5,4)`), so the backtest and the live record bin alike.
- `mean_absolute_error`: the expected margin against home score minus away score.

**`app/predictions/backtest.py`** `run_backtest(model, final_games)` calls `model.replay` once and scores each `RatedGame.forecast` (made from the ratings before its game) whose season is in 2005-06…2025-26: walk-forward as a filter, one code path with the live batch. The replay starts at `REPLAY_FROM_SEASON` 2003-04; 2003-04 and 2004-05 are burn-in; 2026-27 onward is the live record's, never the backtest's. `BacktestReport` holds `overall`, `by_game_type`, `by_season` (each a `ScoreBlock`), `new_franchises` (teams first seen after 2003-04, with that game) and `model.params()`. No parameter was fitted, so the record is out of sample in time and in parameters ([[wiki/GeneralContext/Decisions/0039-our-prediction-disclosure-and-immutability|ADR 0039]]).

**`app/predictions/forecasting/registry.py`** `MODELS` maps a key to its class (`elo-mov-1` → `EloMov1`).

**The command** prints the report and writes nothing, so it is safe against any database (the full local load on port 5433 in practice), from `backend/`:

```powershell
python scripts/predictions_backtest.py --model elo-mov-1
```

**Measured numbers: none yet.** The Kaggle history was not on hand for the 2026-12-03 run, so no full-load report exists. The batch stores the same backtest as the model's `prediction_backtests` row on its first run (`PREDICTIONS-009`), and that row's numbers are the published ones until a full-load run is pasted here.

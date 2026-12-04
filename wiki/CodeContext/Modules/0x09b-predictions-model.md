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

**Measured (production's stored row, 2026-12-04 01:15 UTC).** The batch's first run stored `elo-mov-1`'s `prediction_backtests` row over the production history; `GET /predictions/model` serves it. 2005-06…2025-26, 27,061 games: **accuracy 0.6605, Brier 0.2134, log loss 0.6152**. The row holds only the overall scores and calibration; the per-season, game-type and margin breakdowns need the command above against a full local load, which the Kaggle history was not on hand for.

| Favourite's p | n | Mean forecast | Observed |
|---|---|---|---|
| 0.50–0.55 | 3,840 | 0.525 | 0.521 |
| 0.55–0.60 | 3,807 | 0.575 | 0.556 |
| 0.60–0.65 | 3,895 | 0.625 | 0.602 |
| 0.65–0.70 | 3,845 | 0.675 | 0.643 |
| 0.70–0.75 | 3,436 | 0.724 | 0.685 |
| 0.75–0.80 | 2,995 | 0.775 | 0.753 |
| 0.80–0.85 | 2,476 | 0.824 | 0.782 |
| 0.85–0.90 | 1,853 | 0.873 | 0.846 |
| 0.90–1.00 | 914 | 0.923 | 0.903 |

**Weakness: overconfident.** The favourite wins less often than forecast in every bin, by 0.4 to 4.2 points, largest at 0.65–0.75 (3.1, 3.9) and 0.80–0.85 (4.2). Published as measured; per [[wiki/GeneralContext/Decisions/0040-predictions-track-answers|ADR 0040]] item 11 it is a backlog row, not a change to `elo-mov-1`.

## The live run (`PREDICTIONS-009`)

**The migration** `c4e8a2f6d0b3` (after `a9c2f5e8b1d4`) registers `elo-mov-1`: name "Elo with margin of victory", status `live`, `featured`, `code_ref` `app.predictions.forecasting.elo.EloMov1`, and `params` as a literal that a test pins to `EloMov1().params()` (`mov_formula_verified` false). Its downgrade deletes the model's `team_ratings`, `prediction_backtests` and row, but refuses with `RuntimeError` ("elo-mov-1 has <n> stored predictions") while any prediction exists: the record is public. In a dev database, run `seed_dev_predictions.py --unfeature` first ([[0x09-predictions]] "Dev forecasts").

**Order.** The batch settles, commits, publishes `PicksSettled`, then `batch_handler.run_model_step` calls `app.predictions.live.refresh_forecasts(session, now=<UTC now>)` and commits. All four run under the one session-level `PREDICTIONS_LOCK_KEY` lock `settlement.locked` holds for the whole run. A forecast error rolls back only the forecast transaction; settlement stays committed and published, and every record is reported in `batchItemFailures` so SQS retries. The batch runs whatever `PREDICTIONS_ENABLED` says.

**`refresh_forecasts`** runs every `live` model in id order (a live key missing from `registry.MODELS` raises `LookupError`), does not commit, and returns one `ForecastRunReport` each (`games_replayed`, `ratings_written`, `ratings_rewritten`, `backtest_stored`, `inserted`, `refreshed`, `unchanged`, `skipped_locked`), logged as one line starting with the key (`elo-mov-1: …`). It reads only `final_games(session, "2003-04")` and `upcoming_games`, and its statement count does not grow with the number of games.

- **Ratings.** One replay of everything, each run. `team_ratings` is a cache of it: one row per team per game (`game_date` the ET date, `rating_before`/`rating_after` at the column's 2 places). New rows are appended in one batched insert. When a stored row differs from the replay, or its game is no longer replayed (a resolved correction), the model's set is deleted and rewritten in the same transaction, and the earliest differing `nba_game_id` is logged.
- **Backtest on first run.** With no `prediction_backtests` row, the run stores `run_backtest`'s overall block (2005-06–2025-26, `games`, `accuracy`, `brier`, `log_loss`, the 9 bins, `code_ref` the class's dotted path, `ran_at`). With 0 scored games it logs and stores nothing; a later run stores it. Never a second row.
- **Window.** A game is forecast when `now < tipoff_at <= now + 7 days`, where `tipoff_at` is `service.lock_at(game)`, the pick lock (00:00 ET for a time-TBD game). Both teams must be decided.
- **Upsert.** One read of the model's non-void rows for the window, then at most one batched insert and one batched update. New: `open`, `home_win_prob` to 4 places and `expected_margin` to 1 (`ROUND_HALF_UP`), `expected_total` null, `inputs` = `Forecast.inputs`, `computed_at` = now. An `open` row whose stored tip-off is still ahead is updated only when a forecast column, the teams or the tip-off changed, so `computed_at` moves only when the forecast did. A row whose stored tip-off has passed is never written (ADR 0039): counted in `skipped_locked`, logged, and the run goes on (a postponed game keeps its frozen row until settlement voids it).

**The CLI** runs the same step by hand under the lock, commits and prints each line and the elapsed time:

```powershell
python scripts/predictions_run.py forecast
```

**Measured runtime:** production's first run (2026-12-04): `elo-mov-1: 29968 games replayed, 59936 ratings written, backtest stored, forecasts 22 inserted`, `forecast step took 11.7s`; the whole invocation 12.4 s, 350 MB of the Lambda's 1,024 MB. Later runs append only new rows.

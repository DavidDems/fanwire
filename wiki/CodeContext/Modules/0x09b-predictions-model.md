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
| MOV multiplier | `(margin + 3) ** 0.8 / (7.5 + 0.006 × winner_diff)` | DiPerna (2023) restating 538's footnote; **verified** against 538's own ratings (below) |

- `p_home = 1 / (1 + 10 ** (-(R_home + H - R_away) / 400))`; the home team gains `K × M × (S - p_home)` and the away team loses exactly that (zero-sum). `winner_diff` includes `H`.
- **Start:** a team first seen in the first replayed season starts at 1500; one first seen later (Charlotte, 2004-05) at 1300. **Carryover** applies before a team's first game of a new season. `H` is 0 on a neutral floor.
- `replay` sorts by (`date`, `nba_game_id`), skips 0-0 games and raises `ValueError` on a scored tie. Each `RatedGame.forecast` is what `predict` returns from the ratings before it: walk-forward and live share one path. `inputs` holds `home_rating`, `away_rating` (after carryover, 4 places), `home_advantage`, `home_last_game`, `away_last_game`, `last_game`. `expected_total` is null. 30,000 games replay in about 0.2 s.
- **The margin formula's check** ([[wiki/GeneralContext/Decisions/0040-predictions-track-answers|ADR 0040]] item 8): `python scripts/elo_538_check.py <path to nbaallelo.csv>` from `backend/` replays each 2004–2015 row of 538's file from its own `elo_i` and prints the sha256, the `elo_n` match rate within 0.1, the forecast match within 0.001 and the carryover check; it exits 0 at 99.0 % or more. Only a 0 exit may set `MOV_FORMULA_VERIFIED` true. **It passed on 2026-12-04:** 15,484 of 15,485 rows match `elo_n`, every forecast and all 358 carryovers match. The one mismatch, the 2015 Finals Game 5 (GSW 104–91), is 538's own: its stored change is exactly the formula at a margin of 8. So `MOV_FORMULA_VERIFIED` is true (`PREDICTIONS-012`), and `GET /predictions/model` serves `mov_formula_verified` true from the stored `params`.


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

**Measured (production's stored row, 2026-12-04 01:15 UTC).** The batch's first run stored `elo-mov-1`'s `prediction_backtests` row over the production history; `GET /predictions/model` serves it. 2005-06…2025-26, 27,061 games: **accuracy 0.6605, Brier 0.2134, log loss 0.6152**. The row holds only the overall scores and calibration; the breakdowns are in "The full local load" below.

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

### The full local load (2026-12-04)

The command above against a throwaway Postgres on port 5433: `alembic upgrade head`, the Kaggle dataset (Eoin Moore, downloaded 2026-12-04) loaded from 2003-04 by `scripts/load_nba_history.py` in 84 s, then `d7f3b9e1a5c2` re-run (`alembic downgrade c4e8a2f6d0b3`, `alembic upgrade head`) so the two finals Kaggle stores as ties (20400090, 21000028) read 105–102 and 90–91; no other tie. 2024-25's `LeagueSchedule24_25.csv` was left out of the data directory, because the loader refuses its old header ([[0x02b-events-loading]] "The schedule"); played seasons need no schedule file. 29,978 games replayed, 1.2 s.

**Overall**, 27,068 games: **accuracy 0.6606, Brier 0.2134** (coin flip 0.25, home-win baseline 0.2433), **log loss 0.6152, margin MAE 10.06** points.

**Against production's row:** 7 more games, accuracy +0.0001, Brier and log loss equal. Production's past seasons come from its one full load of an earlier copy of the dataset (29,646 games); its daily refresh loads only the current season ([[0x02b-events-loading]] "The daily refresh"). At least 2 of the 7 are 22400627 and 22400988, 2024-25 games that earlier copy held as 0–0 and the loader skipped; the dataset now has their scores. The other 5 are not identified (that would need a read of production, which this report does not make). The calibration bins differ by at most 5 games.

| Game type | Games | Accuracy | Brier | Home-win baseline | Log loss | Margin MAE |
|---|---|---|---|---|---|---|
| regular | 25,268 | 0.6613 | 0.2129 | 0.2437 | 0.6141 | 10.01 |
| playoffs | 1,760 | 0.6517 | 0.2201 | 0.2356 | 0.6307 | 10.85 |
| play-in | 37 | 0.6486 | 0.2204 | 0.2191 | 0.6323 | 10.94 |
| cup-final | 3 | 0.6667 | 0.3077 | 0.2222 | 0.8299 | 14.66 |

| Season | Games | Accuracy | Brier | Log loss | Margin MAE |
|---|---|---|---|---|---|
| 2005-06 | 1,319 | 0.660 | 0.2157 | 0.6207 | 9.18 |
| 2006-07 | 1,309 | 0.645 | 0.2194 | 0.6296 | 9.48 |
| 2007-08 | 1,316 | 0.687 | 0.2013 | 0.5868 | 9.70 |
| 2008-09 | 1,315 | 0.690 | 0.1972 | 0.5767 | 9.29 |
| 2009-10 | 1,312 | 0.693 | 0.2017 | 0.5886 | 9.59 |
| 2010-11 | 1,311 | 0.683 | 0.2020 | 0.5892 | 8.92 |
| 2011-12 | 1,074 | 0.670 | 0.2083 | 0.6042 | 9.45 |
| 2012-13 | 1,314 | 0.674 | 0.2035 | 0.5918 | 9.39 |
| 2013-14 | 1,319 | 0.651 | 0.2127 | 0.6127 | 9.46 |
| 2014-15 | 1,311 | 0.666 | 0.2085 | 0.6033 | 9.62 |
| 2015-16 | 1,316 | 0.695 | 0.1996 | 0.5833 | 9.51 |
| 2016-17 | 1,309 | 0.648 | 0.2192 | 0.6280 | 10.07 |
| 2017-18 | 1,312 | 0.666 | 0.2149 | 0.6197 | 9.98 |
| 2018-19 | 1,312 | 0.652 | 0.2149 | 0.6186 | 10.31 |
| 2019-20 | 1,143 | 0.642 | 0.2252 | 0.6421 | 10.32 |
| 2020-21 | 1,171 | 0.608 | 0.2336 | 0.6603 | 11.39 |
| 2021-22 | 1,323 | 0.642 | 0.2272 | 0.6493 | 11.29 |
| 2022-23 | 1,320 | 0.631 | 0.2307 | 0.6557 | 10.27 |
| 2023-24 | 1,319 | 0.641 | 0.2182 | 0.6251 | 11.24 |
| 2024-25 | 1,321 | 0.647 | 0.2186 | 0.6271 | 11.28 |
| 2025-26 | 1,322 | 0.675 | 0.2109 | 0.6122 | 11.61 |

| Favourite's p | n | Mean forecast | Observed |
|---|---|---|---|
| 0.50–0.55 | 3,840 | 0.5247 | 0.5214 |
| 0.55–0.60 | 3,812 | 0.5753 | 0.5569 |
| 0.60–0.65 | 3,893 | 0.6250 | 0.6018 |
| 0.65–0.70 | 3,848 | 0.6745 | 0.6435 |
| 0.70–0.75 | 3,437 | 0.7245 | 0.6855 |
| 0.75–0.80 | 2,993 | 0.7745 | 0.7524 |
| 0.80–0.85 | 2,476 | 0.8239 | 0.7823 |
| 0.85–0.90 | 1,854 | 0.8734 | 0.8463 |
| 0.90–1.00 | 915 | 0.9226 | 0.9005 |

**Weaknesses found**, each a backlog row per ADR 0040 item 11, none a change to `elo-mov-1`:

- **The playoffs:** Brier 0.2201 against the regular season's 0.2129, and only 0.0155 under its home-win baseline (regular: 0.0308).
- **Seasons since 2019-20:** the home team won 0.545–0.581 of games (0.576–0.613 before), while `H` stays 100; 2020-21 is the worst season (accuracy 0.608, Brier 0.2336), 2022-23 the next.
- **The margin:** MAE rises from 8.9–9.7 (2005-06…2015-16) to 10.0–11.6 after.

The play-in (37) and Cup final (3) are too few games to judge.

## The live run (`PREDICTIONS-009`)

**The migration** `c4e8a2f6d0b3` (after `a9c2f5e8b1d4`) registers `elo-mov-1`: name "Elo with margin of victory", status `live`, `featured`, `code_ref` `app.predictions.forecasting.elo.EloMov1`, and `params` as a literal (`mov_formula_verified` false). The data migration `f4c8e2a6b9d3` (after `e2a6c8f4b7d1`, `PREDICTIONS-012`) sets that one key true on the row (false on downgrade), so a test pins the row at head to `EloMov1().params()`. Its downgrade deletes the model's `team_ratings`, `prediction_backtests` and row, but refuses with `RuntimeError` ("elo-mov-1 has <n> stored predictions") while any prediction exists: the record is public. In a dev database, run `seed_dev_predictions.py --unfeature` first ([[0x09-predictions]] "Dev forecasts").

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

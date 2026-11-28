# PREDICTIONS-008: metrics and the walk-forward backtest

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

ADR 0039 shows two records, never merged: the historical record (a backtest,
out of sample in time and in parameters) and the live record. This unit builds
the first one's arithmetic and the script that produces it, and the PR
publishes the numbers as measured, with no approval step (ADR 0040 item 9). The
same `metrics` functions serve the live record in PREDICTIONS-010 and the
stored backtest row in PREDICTIONS-009, so they are written once here.

## Design

- **`metrics.py` is model-agnostic and pure.** Pairs of
  `(home_win_prob, home_won)`, nothing else. The favourite's side only matters
  for accuracy and calibration, so each game counts once.
- **Accuracy here gives half credit at exactly 0.5** (the spec's rule). The
  boards' ghost row (010) is a different count: the ghost picks home at 0.5
  and is won or lost, like a user. Keep the two apart; don't reuse one for the
  other.
- **Bins on the rounded q.** `home_win_prob` is stored as numeric(5,4), so
  binning on q rounded to 4 places makes the backtest and the live record bin
  the same way and makes the edges testable without float surprises. The last
  bin is closed at 1.0.
- **Baseline Brier** h(1 - h), where h is the scored set's home-win rate. It is
  printed beside 0.25, not stored: `prediction_backtests` has no column for it
  (`39-predictions-data.md`), and ADR 0039 item 4 shows only the coin flip.
- **`backtest.py` calls `model.replay` once.** PREDICTIONS-007 made each
  `RatedGame.forecast` the forecast made from ratings before that game, so the
  walk-forward is a filter over the replay, not a second loop. That keeps the
  backtest and the live batch on one code path, which is what makes the
  record honest.
- **Seasons are compared as strings.** "2005-06" to "2025-26" sort correctly as
  text inside this century; a constant tuple of the scored range is equally
  fine. Don't parse them with anything new.
- **`registry.py`** maps a model key to its class. The script's `--model` uses
  it here; PREDICTIONS-009's batch uses it to find the code for each `live`
  row. One entry today.
- **The script writes nothing.** The batch stores the backtest row (009). A
  print-only script is safe to run against any database, and the end-to-end
  test proves it by checking three tables stay empty.
- **`new_franchises`** is the data check the track brief asks for ("check the
  start rule against the data"): in the Kaggle data the only franchise not in
  2003-04 is Charlotte (`nba_team_id` 1610612766, `app/events/dataset.py`
  `TEAMS`). The backtest derives it from the replay (a team whose first
  `RatedGame` is after the first season), so it doesn't depend on Elo.

## Running it for the PR

The unit's Director, from `backend/` with the venv, against a throwaway
Postgres on port 5433 holding the full load (`0x02b-events-loading.md`
"Measured": about 133 s, once; a second load writes nothing, so don't reload
between runs):

1. Start the throwaway Postgres on 5433 and run `alembic upgrade head` on it.
2. `scripts/load_nba_history.py --data-dir C:\data\nba` (or
   `C:\data\nba-refresh`) with `DATABASE_URL` on 5433.
3. `scripts/predictions_backtest.py --model elo-mov-1` with the same
   `DATABASE_URL`; paste the output into the PR.

NBA Elo usually picks about two-thirds of winners. Don't quote a number
before the run; don't change a parameter after it (ADR 0039, ADR 0040 item
11). A weakness is a backlog row for `elo-mov-2` or track 44.

## Traps

- **The scored range ends at 2025-26.** 2026-27 is the live season: its
  games belong to the live record, never the backtest, even when they are in
  the database.
- **`log_loss` must not blow up** on a forecast of exactly 0 or 1: clip.
- **Empty bins are present with n = 0**, so the page and the jsonb always
  have the same 9 rows.
- **Test DB tables.** The end-to-end test uses `Base.metadata.create_all`, so
  it relies on `tests/conftest.py` registering `app.predictions.models` (added
  by PREDICTIONS-002). If 002 didn't, import the models module in this test
  file for its side effect and keep the change local, rather than editing
  `conftest.py`.
- **The script must not import `app.events.models`**; seeding games in the
  test may, since tests seed through the real tables.
- **mypy:** `PredictionModel` is a Protocol; the stub model in the tests
  must satisfy it structurally.
- Roles: tests are `test_agent`; `metrics.py`, `backtest.py`, `registry.py`
  and the script are `code_agent`; `0x09` is `context_maintainer`.

## Director follow-ups

- `wiki/GeneralContext/index.md` Current state: one line with the measured
  accuracy and Brier once this merges.
- `TODO/02-backlog.md`: one row per weakness the PR names.

# PREDICTIONS-009: live forecasts in the batch, and registering `elo-mov-1`

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Track 41 deliverable 3. PREDICTIONS-006 built `PredictionsBatch` with a
`PredictionModel` hook that does nothing; this unit fills it. After it lands
and deploys (flag still off), every coming game has a forecast written before
tip-off, the live record starts accumulating before any user sees it, and the
backtest row exists for `GET /predictions/model` (PREDICTIONS-010). ADR 0039
item 1 is the rule that shapes most of it: written before tip-off, never
changed after, never written late.

## Design

- **Order of a run:** settle (004) → commit → publish `PicksSettled` →
  `refresh_forecasts` in its own transaction. Settlement turns the open
  predictions of newly final games into `final`, so the forecast step never
  sees them as open. A forecast failure must not undo or delay settlement:
  separate transaction, and the publish has already happened. The batch
  reports the records as failed so SQS retries; the retry's settlement is a
  no-op and its forecast step runs again.
- **The lock.** Same `PREDICTIONS_LOCK_KEY`. If 006 holds a session-level
  lock for the whole run, the forecast step runs inside it; if 004/006 used
  `pg_advisory_xact_lock` per transaction, take it again at the start of the
  forecast transaction. Read `batch_handler.py` and `settlement.py` and say
  in the PR which it was.
- **Replay everything, every run.** About 30,000 games replay in seconds
  (007's performance test). Corrections are then free: the replay is the
  truth, and `team_ratings` is a derived cache that is appended to in steady
  state and rewritten when the past changed. Compare at the column's scale
  (round the replay's float to the numeric column's scale, whatever
  PREDICTIONS-002 chose) so float noise never triggers a rewrite. The first
  production run inserts about 60,000 rows; use one batched insert
  (SQLAlchemy `insert().values` over a list, or `executemany`), not one ORM
  object per row.
- **`tipoff_at` is the pick lock.** Whatever helper PREDICTIONS-003 wrote to
  compute `lock_at` from a schedule row (naive ET `date`, `time_tbd`), call it.
  If it is private to the picks code, move it to a shared module inside
  `app/predictions/` (granted) rather than copying it. A forecast and a pick
  on the same game then lock at the same instant, and a time-TBD game's
  forecast freezes at 00:00 ET, like its picks.
- **The upsert never meets the trigger.** The trigger (002) refuses any
  forecast-column change once `OLD.tipoff_at <= now()`. The run therefore
  reads the existing rows first and never writes one whose stored tip-off has
  passed. That case is real: a postponed game still shows in the schedule with
  a later date while its old prediction is locked. Settlement voids it 96 h
  after its lock; only then can a new prediction be inserted (the partial
  unique index excludes `void` rows). Writing it anyway would raise and fail
  the whole run.
- **"Writes nothing new" means no write at all**, not "writes the same
  values": compare before updating so `computed_at` only moves when the
  forecast moved. That keeps `computed_at` meaningful on the page.
- **`inputs`** is 007's `Forecast.inputs` as is: `home_rating`,
  `away_rating` (after carryover), `home_advantage` (100, or 0 for a Cup
  final), `home_last_game`, `away_last_game`, `last_game`. Enough to explain
  and audit any forecast later, and to see the "older ratings" case (a team
  whose latest game wasn't loaded yet).
- **The backtest row on the first run.** The batch Lambda runs the same
  `run_backtest` as the script (008), only when the model has no row. `code_ref`
  is the implementing class's dotted path: the runtime has no git SHA (the
  image carries none; `/health/version` reads `pyproject.toml`), and the key
  already versions the model (a new model is a new key, ADR 0039 item 6).
- **The migration is data only.** It writes the params as a literal (a
  migration must not import app code that may change later), and a test pins
  them to `EloMov1().params()`. `featured` true is safe: the partial unique
  index allows one featured row, and this is the first in production (in
  dev, see the `dev-fixture` trap).
- **The flag doesn't gate the batch.** `PREDICTIONS_ENABLED` gates routes
  only. The live record must start before launch (brief 41 "Done").

## Traps

- **`dev-fixture` in a dev database** (ADR 0049 item 8). `PREDICTIONS-011`'s
  `seed_dev_predictions.py` registers a featured `dev-fixture` model. On a dev
  database where it is still featured, this unit's migration (`elo-mov-1`,
  `featured` true) fails `alembic upgrade head` on `backend-dev` start, on
  the partial unique index `ux_prediction_models_featured`. Before the
  migration runs there, run
  `docker compose exec backend-dev python scripts/seed_dev_predictions.py --unfeature`
  (it also retires the model, so `refresh_forecasts` never meets a live key
  missing from the registry), or `docker compose down` (dev Postgres has no
  volume, so that wipes everything; `model_predictions` rows can never be
  deleted otherwise). Say so in the PR's browser and local-run steps. The
  migration tests start from an empty schema and are unaffected.
- **Clocks.** The window filter uses the run's `now` (passed in, so tests fix
  it); the trigger uses the database's `now()`. Tests that put a row's tip-off
  in the past set it well clear (1 hour) of both.
- **Undecided teams** never reach the model: `upcoming_games` returns only
  games with both teams decided (EVENTS-023). The test inserts the
  `scheduled_games` row with a null team and checks no prediction appears, so
  it proves the whole path.
- **Don't write the window's predictions for a non-`live` model** (`backtest`
  or `retired`). Only `live` rows run.
- **A game already final** but still in `scheduled_games` has a past
  tip-off, so the window drops it; don't add a second check against `games`.
- **Quantize with `Decimal`**, `ROUND_HALF_UP`, before comparing with the
  stored numeric, or every rerun will look changed.
- **The correction test** edits `games` directly in the test to simulate a
  resolved `GameConflict`; that is test seeding, not app code.
- **Grep test for the connection rule:** no `app.events.models` import and no
  `games`/`scheduled_games` table name in `app/predictions/**/*.py`.
- Backend proof is CI's backend-test; testcontainers can't start the Reaper on
  this machine.
- Roles: tests (including the migration test) are `test_agent`; `live.py`,
  the batch, the script and the migration are `code_agent`; `0x09` is
  `context_maintainer`.

## Director follow-ups

- No infra change. After the deploy, confirm the Migration Lambda run
  registered the model, and after the first scheduled run check the batch log for the
  `elo-mov-1:` line and the `prediction_backtests` row (brief 41 "Done").
- `wiki/GeneralContext/index.md` Current state: the live record's start date.

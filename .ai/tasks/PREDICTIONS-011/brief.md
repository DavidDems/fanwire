# PREDICTIONS-011: dev forecasts, `scripts/seed_dev_predictions.py`

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

ADR 0049 builds the predictions UI (tracks 42 and 43) before track 41's model
exists. Without a forecast, "Our prediction" renders nothing (FRONTEND-062),
both pick buttons read "+10" (FRONTEND-064), Beat the model stays empty
(FRONTEND-066) and "vs our prediction" never shows (FRONTEND-067). This unit
gives `backend-dev` forecasts that look real enough to see each of those, and
never reach production. Item 2 of the ADR is the decision; item 8 is the rule
for handing over to `elo-mov-1`.

## Design

### Shape: a script, like `seed_perf.py`

`backend/scripts/seed_dev_predictions.py`, run inside `backend-dev`:

```powershell
docker compose exec backend-dev python scripts/seed_dev_predictions.py
```

It follows `scripts/seed_perf.py`: `BACKEND_ROOT` on `sys.path`,
`ALLOWED_ENVIRONMENTS = ("development", "perf")` checked before anything else,
`make_engine` from `get_settings()`, one transaction. `backend-dev` sets
`ENVIRONMENT=development` (`docker-compose.yml`), and no deployed function
does, so the refusal is what keeps it out of production. A unit and not hand
SQL, because the rows must respect `ux_prediction_models_featured`,
`ux_model_predictions_model_game_live` and the freeze trigger (`0x09a`, on
track 39's branch until it merges), and testers run it every day.

### What it writes

- **One model, `dev-fixture`**, status `live`, featured. The forecast read
  shows the *featured* model's non-void prediction, so featuring it is what
  makes the UI show it. A model that is already featured and isn't
  `dev-fixture` (in practice `elo-mov-1`) wins: the script exits 1 and
  writes nothing.
- **One `open` row per game in the next 7 days**, from
  `upcoming_games` and `lock_at` (the same instants PREDICTIONS-009 will
  use), with a deterministic, non-round probability: a home edge of 0.06
  plus a jitter of ±0.19 hashed from `nba_game_id`, clamped to 0.25–0.75.
  The jitter crosses 0.5, so some home teams are underdogs: Beat the model
  and "vs our prediction" need picks against a forecast under 0.5.
- **Nothing else.** No team, game, schedule row or user; no ratings,
  backtest or record. `/predictions/model` stays all null (PREDICTIONS-010
  fills it).

### Rerun daily

A forecast must exist before tip-off (ADR 0039 item 1), and the trigger
refuses a write once a row's tip-off has passed. So testers rerun the script
each day, as they rerun `predictions_run.py settle` after loading the latest
refresh (`scripts/load_nba_history.py --data-dir <dir>`). A rerun inserts the
new days, leaves equal rows alone, and skips locked ones.

### `--unfeature`

Sets featured false **and status `retired`**. Both matter before
PREDICTIONS-009 lands in a dev database: its migration inserts `elo-mov-1`
featured (the partial unique index allows one), and its `refresh_forecasts`
runs every `live` model through a registry that has no `dev-fixture`.
`dev-fixture`'s rows stay: `model_predictions` rows can never be deleted
(the trigger), and they stop showing once another model is featured.
`docker compose down` is the other way out (dev Postgres has no volume).

## Traps

- **`now()`, not the client clock.** The trigger compares with the
  database's `now()`, and the tests' fixed clock
  (`tests/predictions/db_clock.py`) replaces it, so read `SELECT now()` once.
- **Quantize with `Decimal`**, `ROUND_HALF_UP`, before comparing with the
  stored numeric, or every rerun looks changed.
- **Don't import `app.events.models`.** Upcoming games come from
  `app.events.service.upcoming_games` only (the connection rule).
- **The probability must not depend on the run.** No `random`, no time:
  the same game always gets the same value, so screenshots and tests agree.
- **Ids.** The tests' synthetic rows use 9_600_000_000 + n (teams) and
  9_610_000_000 + n (games), clear of every range other scripts and specs
  reserve (the criteria list them). The script reserves none, because it
  writes no keyed rows.
- Script tests run the way `tests/test_seed_perf.py` runs `seed_perf.py`:
  `DATABASE_URL` pointing at a migrated test database, one database per
  state.
- Roles: tests `test_agent`; the script `code_agent`; `0x09`
  `context_maintainer`.

## Director follow-ups

- `wiki/CodeContext/Standards/build-deployment.md` or `AGENTS.md` "Build /
  test / run": one line for the command, next to `seed_dev.py`, if the
  human wants it there.
- When PREDICTIONS-009 has merged and run in dev, the script stays useful
  only for a fresh database before the first forecast run; decide then
  whether to keep it.

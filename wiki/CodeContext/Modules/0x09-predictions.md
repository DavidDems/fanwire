---
type: reference
---

# 0x09 — Predictions

**Agent-facing.** Current-state only. Module boundaries and the connection rule are in [[0x00-architecture]] (not repeated here). The decisions are [[wiki/GeneralContext/Decisions/0037-predictions-module-and-batch-lambda|ADR 0037]] (the module and the switch), [[wiki/GeneralContext/Decisions/0038-picks-scoring-and-leaderboards|ADR 0038]] (picks, scoring, boards) and [[wiki/GeneralContext/Decisions/0040-predictions-track-answers|ADR 0040]] (the human's answers).

`predictions/` lets a user pick the winner of an upcoming NBA game, locks the pick at tip-off, settles it into a points ledger and serves the boards. `PREDICTIONS-001` fixed the API contract before any behaviour, so the frontend can generate its types early; later units fill the stub bodies without changing a route or a schema name. A change to either is a contract change and goes back to the Director.

## The package

| File | Unit | Holds |
|---|---|---|
| `__init__.py`, `schemas.py`, `routes.py`, `dependencies.py` | `PREDICTIONS-001` | the contract, the router, the switch |
| `models.py` | `PREDICTIONS-002` | the six tables and the `model_predictions` trigger |
| `service.py` | `PREDICTIONS-002`, `-003`, `-005` | account removal, picks, reads |
| `scoring.py`, `rate_limit.py` | `PREDICTIONS-003` | `ScoringRule` (Strategy), the 300-an-hour pick limiter |
| `settlement.py` | `PREDICTIONS-004` | settlement |
| `boards.py` | `PREDICTIONS-005` | the leaderboards |

## The switch

`Settings.predictions_enabled` (`PREDICTIONS_ENABLED`, default false). One dependency reads it: `app.predictions.dependencies.require_predictions_enabled`, attached once at the router (`APIRouter(prefix="/predictions", tags=["predictions"], dependencies=[...])`). Off, every route answers 404 `{"detail": "Not Found"}`, exactly what an unknown path answers. FastAPI runs router dependencies first, so the 404 comes before auth (no 401 reveals the route), before body validation (a bad `side` is 404, not 422) and before any session opens. Malformed JSON is still 422, since the body is decoded before dependencies run. The routes stay in the OpenAPI schema either way.

## Routes (under `/predictions`)

| Route | Caller | Answers |
|---|---|---|
| `GET /games?season=&date_from=&date_to=&team_id=` | optional | `PredictionGamesOut`; 404 "Season or team not found"; 422 |
| `GET /games/{nba_game_id}` | optional | `PredictionGameOut`; 404 "Game not found" |
| `PUT /picks/{nba_game_id}`, body `PickIn` | active | 200 `PickOut`; 404 "Game not found"; 409 `pick_locked` / `teams_not_decided`; 422; 429 "pick rate limit exceeded" |
| `DELETE /picks/{nba_game_id}` | active | 204; 404 "Game not found"; 409 `pick_locked` |
| `GET /me/picks?season=&state=&before_id=` | active | `MyPicksOut`, 25 a page, newest id first; `state` is `open` or `settled` (won, lost or void) |
| `GET /users/{user_id}/record?season=` | none | `PickRecordOut`; 404 "User not found" |
| `GET /leaderboards?board=&period=&key=&scope=&before_rank=` | optional | `PredictionBoardOut`; 401 `sign_in_required` for `following` as a guest; 422 |
| `GET /model` | none | `PredictionModelOut` |

"Active" is `get_current_user`, "optional" `get_optional_current_user`; both are attached in the route decorator. `season` is `^\d{4}-\d{2}$` wherever it is taken, and required only on `GET /games`. `board` defaults to `points` and `scope` to `global`; `period` (`month`, `season`) and `key` are required. `before_rank` and `next_before_rank` are an opaque keyset cursor (`PREDICTIONS-005` encodes it). Every status above is declared in `responses=` now, so the later units don't change `backend/openapi.json`.

**Stub bodies** until the units fill them: `/games` is `{"games": []}`; `/games/{id}` and both pick writes are 404 "Game not found"; `/me/picks` is an empty last page; `/record` is zeros with `accuracy` null; `/leaderboards` is empty with `minimum` per the rule below; `/model` is all null until `PREDICTIONS-010`.

**Board minimums** (ADR 0040 item 1): 15 settled picks for `points`/`month`, 50 for `points`/`season`, 10 for `beat_model`, 0 for any `following` board. The constants are in `routes.py` until `PREDICTIONS-005` moves them to `boards.py`.

## Schemas

`PickIn`, `PickOut`, `OurPredictionOut`, `PickPointsOut`, `CommunitySplitOut`, `PredictionGameOut`, `PredictionGamesOut`, `MyPickOut`, `MyPicksOut`, `VsModelOut`, `PickRecordOut`, `PredictionBoardUserOut`, `PredictionBoardEntryOut`, `PredictionBoardMeOut`, `PredictionModelRowOut`, `PredictionBoardOut`, `CalibrationBinOut`, `BacktestOut`, `LiveRecordOut`, `PredictionModelOut`. `tests/predictions/test_contract.py` pins each one's fields.

- Names are prefixed where a short name would collide with an events component (`LeaderBoardOut`, `RecordOut`, `GameOut`); a duplicate would make FastAPI emit `app__predictions__schemas__X` into the generated types.
- `MyPickOut.picked_team` and `opponent` reuse `app.events.schemas.TeamRefOut`; `PredictionBoardUserOut` reuses `app.users.schemas.AvatarInnerColor` and `AvatarOuterColor`. Importing another module's schemas is allowed; its models are not.
- Probabilities (`home_win_prob`, `model_prob`), the community shares (0..1) and every `accuracy` are JSON numbers rounded to 4 decimal places at validation, never `Decimal` strings (the tables store `numeric(5,4)`).

## Schema (`PREDICTIONS-002`, migration `a619a53544cb`)

Six tables in `app/predictions/models.py`, every id a bigint `Identity(always=True)`. Foreign keys to `teams` and `users` are bare strings (`ForeignKey("teams.id")`), so the module imports no other module's models. `nba_game_id` is never a foreign key: `scheduled_games` rows are deleted when a season's file drops them.

| Table (class) | Columns | Constraints and indexes |
|---|---|---|
| `prediction_models` (`ModelVersion`; `PredictionModel` is the Strategy's name) | `key` text, `name` text, `description` text, `params` jsonb default `'{}'`, `code_ref` text, `status` text, `featured` bool default false, `created_at` | `uq_prediction_models_key`; `ck_prediction_models_status` (backtest, live, retired); partial unique `ux_prediction_models_featured` on `featured` WHERE `featured` |
| `prediction_backtests` (`Backtest`) | `model_id` → prediction_models, `first_season`, `last_season`, `games` int, `accuracy` numeric(5,4), `brier` numeric(5,4), `log_loss` numeric(6,4), `calibration` jsonb, `code_ref`, `ran_at` | `ix_prediction_backtests_model_id_ran_at` |
| `team_ratings` (`TeamRating`) | `model_id` → prediction_models, `team_id` → teams, `nba_game_id`, `game_date` date, `season`, `rating_before`, `rating_after` numeric(7,2) | `uq_team_ratings_model_team_game` (model, team, game) |
| `model_predictions` (`ModelPrediction`) | `model_id` → prediction_models, `nba_game_id`, `season`, `home_team_id`, `away_team_id` → teams, `tipoff_at` timestamptz, `home_win_prob` numeric(5,4), `expected_margin` numeric(5,1), `expected_total` numeric(5,1) null, `inputs` jsonb, `computed_at`, `status` default `open`, `home_won` bool null | `ck_model_predictions_home_win_prob` (0..1); `ck_model_predictions_status` (open, final, void); `ck_model_predictions_home_won` (open has none, final has one, void either); partial unique `ux_model_predictions_model_game_live` (model, game) WHERE `status <> 'void'`; `ix_model_predictions_nba_game_id_status` |
| `picks` (`Pick`) | `user_id` → users, `nba_game_id`, `season`, `game_date` date (US Eastern), `picked_side`, `picked_team_id` → teams, `model_prediction_id` → model_predictions null, `model_prob` numeric(5,4) null, `points_if_correct` smallint, `status` default `open`, `created_at`, `updated_at` (no `onupdate`), `settled_at` null | `ck_picks_picked_side` (home, away); `ck_picks_points_if_correct` (10..20); `ck_picks_status` (open, won, lost, void); `ck_picks_model_prob` (both null or both set); partial unique `ux_picks_user_game_live` WHERE `status <> 'void'`; `ix_picks_nba_game_id_status`; `ix_picks_user_id_season`; `ix_picks_user_id_updated_at` (the 300/h limiter); partial `ix_picks_season_game_date_settled` (season, game_date, user_id) WHERE won or lost (the boards) |
| `points_ledger` (`LedgerEntry`) | `user_id` → users, `pick_id` → picks, `delta` int, `kind`, `season`, `game_date` date, `created_at` | `ck_points_ledger_kind_sign` (`award` positive, `reversal` negative); `ix_points_ledger_season_game_date_user_id`; `ix_points_ledger_pick_id` |

Timestamps are timestamptz, default `now()`; the text columns are not null unless marked.

## The prediction freeze (ADR 0039 item 1)

`model_predictions_guard()` (plpgsql) runs as `trg_model_predictions_guard`, BEFORE UPDATE OR DELETE, for each row:

- `DELETE` always raises.
- An `UPDATE` with `OLD.tipoff_at > now()` passes untouched, so the batch's upsert (`ON CONFLICT (model_id, nba_game_id) WHERE status <> 'void' DO UPDATE`) refreshes a forecast until tip-off.
- From tip-off on, a change to any of `id`, `model_id`, `nba_game_id`, `season`, the teams, `tipoff_at`, `home_win_prob`, `expected_margin`, `expected_total`, `inputs` or `computed_at` raises. A no-op passes, and so do three transitions: open → final with `home_won` set, open → void with `home_won` null, final → void with `home_won` unchanged. Anything else raises.
- Every message starts `model_prediction_locked`.

`models.py` holds the SQL once (`GUARD_FUNCTION_SQL`, `GUARD_TRIGGER_SQL`) and attaches it to the table's `after_create`, so `create_all` builds the trigger too; the migration carries a frozen copy. The tests read a fixed database clock (`tests/predictions/db_clock.py`) and run every case against both a `create_all` and an Alembic schema.

## Account deletion (ADR 0046 item 4)

`app.predictions.service.remove_account_predictions(session, user_id)` deletes the account's `points_ledger` rows, then its picks, without committing. `app.account_deletion._cleanup` calls it after `remove_account_posts` and before `remove_account_user`. `model_predictions` are the model's, not the account's, and stay.

## Picks (`PREDICTIONS-003`)

**Scoring** (`scoring.py`, Strategy, ADR 0038 item 2). `ScoringRule.points_if_correct(p: Decimal | None) -> int`; `FlatPlusUpsetBonus` gives 10, plus `round(20 × (0.5 − p))` half up, capped at 10, when `p < 0.5`; 10 when `p` is `None` or `p ≥ 0.5`. `p` outside 0..1 is `ValueError`, a float `TypeError`. Callers use the one instance `SCORING_RULE`. Pinned: 0.4751 → 10, 0.4750 → 11, 0.4250 → 12, 0.2500 → 15, 0.1000 → 18, 0.0251 → 19, 0.0250 → 20.

**The lock** (ADR 0039 item 2). `service.lock_at(game)` takes any of `FinalOutcome`, `ScheduledOutcome` or `UpcomingGame` and returns its `starts_at`: for a time-TBD game, 00:00 US Eastern on its date (2027-03-14 → 05:00Z, 2027-11-07 → 04:00Z).

**`PUT /picks/{nba_game_id}`**, in order: an unknown game (absent from `game_outcomes`) 404 "Game not found"; a final game 409 `pick_locked`, whatever the schedule says; an undecided team 409 `teams_not_decided`; over the limit 429 "pick rate limit exceeded"; then **one statement** writes it, `INSERT … SELECT … WHERE now() < :lock_at ON CONFLICT (user_id, nba_game_id) WHERE status <> 'void' DO UPDATE … WHERE picks.status = 'open' AND now() < :lock_at RETURNING …`, against the database clock (`created_at` and `updated_at` are `now()`). No row written is 409 `pick_locked`. The stored `model_prediction_id` and `model_prob` come from the featured model's non-void prediction (`home_win_prob`, or `1 − p` for away), and `points_if_correct` is `SCORING_RULE` of it, so 10 with no prediction. `game_date` is the Eastern date of the lock. A re-pick keeps the pick's id. A void pick leaves room for a new row (the unique index is partial).

**`DELETE /picks/{nba_game_id}`**: 404 unknown; 409 final; otherwise one `DELETE … WHERE status = 'open' AND now() < :lock_at` hard-deletes the open pick, 204. Deleting nothing is 204 before the lock and 409 `pick_locked` at or after it (one more `SELECT now() >= :lock_at`; the race between the two only flips a no-op's answer). Not rate-limited.

**The limiter** (`rate_limit.py`, ADR 0040 item 3): `PickRateLimiter` (ABC), `PickCountRateLimiter(session, per_hour)` and `FakePickRateLimiter`, wired by `dependencies.get_pick_rate_limiter` from `Settings.pick_rate_limit_per_hour` (`PICK_RATE_LIMIT_PER_HOUR`, default 300). One statement counts the caller's picks with `updated_at > now() - interval '1 hour'`, any status, over `ix_picks_user_id_updated_at`. **Accepted gap:** it counts pick rows touched in the hour, not writes, so churn on one game is left to WAF and the stage throttle; it stops the bot that picks hundreds of games.

**The caller** is typed by a local `Caller` Protocol (`id: int`) on `Depends(get_current_user)`, so the routes never import `app.users.models`.

## Settlement (`PREDICTIONS-004`)

**Every caller**, in this order: `with settlement.locked(session): result = settlement.run(session); session.commit()`, then `settlement.publish(result, bus)` after the block. `run` takes no lock, does not commit and publishes nothing.

**The lock.** `PREDICTIONS_LOCK_KEY = 8_315_402_771_010`, after `app.migrate`'s `…_001` and `app.events.load_handler`'s `…_002`; `tests/test_lock_keys.py` scans every `*_LOCK_KEY = <int>` under `app/` for a clash. `locked()` takes a session-level `pg_try_advisory_lock` on a connection of its own from `session.get_bind().engine`, so the lock spans the caller's commits, and unlocks in a `finally`. A dying process drops it with the connection. Held elsewhere, it raises `SettlementLocked` (a `RuntimeError`) at entry and nothing runs.

**Scope.** Every open pick and prediction; won and lost picks and final predictions of the last `RECHECK_DAYS = 14` US Eastern days, inclusive (a pick's `game_date`, a prediction's Eastern tip-off date); and with `recheck_season`, every one of that season. The clock is one `SELECT now()`, the games one `game_outcomes` call. The decided games' rows are re-read `FOR UPDATE` and decided again, so a concurrent `PUT` cannot slip between the decision and the write. The statement count does not grow with the number of picks.

**Decisions per game.**
- A final whose team on the pick's side is `picked_team_id` decides the pick: won when that side scored more, else lost. Only the picked side is compared, since a pick stores no opponent. A prediction needs both teams to match, and an open one becomes final with `home_won`.
- A final with other teams, or a tie (defensive; the NBA has none), is void.
- A game absent from `game_outcomes` is void. So is a scheduled game at or after `lock_at + Settings.prediction_void_after_hours` (`PREDICTION_VOID_AFTER_HOURS`, default 96, ADR 0048 item 5), read on each run. Before that, it is unchanged.
- Void is final for a pick: a void pick is never in scope again.

**Corrections.** A won pick whose final now says lost becomes lost, and the reverse; a final prediction whose winner or teams changed goes final → void with `home_won` unchanged (the trigger's only move). A settled pick or final prediction whose game is now absent or scheduled is left as it is.

**The ledger**, per pick whose status changed: the target is `points_if_correct` when won, else 0. When the ledger's sum differs, one row with the difference is inserted (`award` when positive, `reversal` when negative; the pick's season and `game_date`; `created_at = now()`). Status changes set `settled_at = now()` and never `updated_at` (the limiter counts it).

**The result.** `SettlementResult` (`picks_won`, `picks_lost`, `picks_voided` count picks that moved to that status, corrections included; `picks_corrected` counts won ↔ lost; `ledger_entries`; `predictions_final`; `predictions_void`; `users`). It holds one `UserSettlement` per user with a changed pick: `user_id`, `season` (the latest), `won`, `lost`, `voided`, `points` (the net of the rows written) and `voided_nba_game_ids` (ascending). `publish` sends one `PicksSettled` per user with exactly those keys on `PostEventBus`. A publish error is logged (event name and exception type) and counted, never raised; it returns the number published.

**The CLI.** `python scripts/predictions_run.py settle [--recheck-season YYYY-YY]` builds its session from `get_settings()`, then locks, runs, commits, releases the lock, and publishes through `app.dependencies.get_event_bus()`. It prints the result as one JSON object and exits 0. Locked: "already running" on stderr and exit 1. Any other failure: exit 1 with the message passed through `app.migrate.redact`. An unknown command exits 2.

## Connection rule

No file under `app/predictions/` imports `app.events.models`, `app.users.models`, `app.posts.models`, `app.media.models` or `app.notifications.models`. `tests/predictions/test_boundary.py` reads the package's import lines to pin it, for every later unit. Game data comes through `app.events.service`'s read interface (`EVENTS-023`), users through `app.users.service` (`USERS-012`).

---
type: reference
---

# 0x09 — Predictions

**Agent-facing.** Current-state only. Module boundaries and the connection rule are in [[0x00-architecture]]. The decisions are [[wiki/GeneralContext/Decisions/0037-predictions-module-and-batch-lambda|ADR 0037]] (the module and the switch), [[wiki/GeneralContext/Decisions/0038-picks-scoring-and-leaderboards|ADR 0038]] (picks, scoring, boards) and [[wiki/GeneralContext/Decisions/0040-predictions-track-answers|ADR 0040]] (the human's answers).

`predictions/` lets a user pick the winner of an upcoming NBA game, locks the pick at tip-off, settles it into a points ledger and serves the boards. `PREDICTIONS-001` fixed the API contract first; a change to a route or a schema name is a contract change and goes back to the Director.

## The package

| File | Unit | Holds |
|---|---|---|
| `__init__.py`, `schemas.py`, `routes.py`, `dependencies.py` | `PREDICTIONS-001` | the contract, the router, the switch |
| `models.py` | `PREDICTIONS-002` | the six tables and the `model_predictions` trigger |
| `service.py` | `PREDICTIONS-002`, `-003`, `-005`, `POSTS-011` | account removal, picks, reads, the pick link for posts ([[0x09a-predictions-schema]]) |
| `scoring.py`, `rate_limit.py` | `PREDICTIONS-003` | `ScoringRule` (Strategy), the 300-an-hour pick limiter |
| `settlement.py` | `PREDICTIONS-004` | settlement |
| `boards.py` | `PREDICTIONS-005` | the leaderboards |

## The switch

`Settings.predictions_enabled` (`PREDICTIONS_ENABLED`, default false). Production sets it `true` on the Api function alone ([[0x00a-architecture-infra]]) since INFRA-012. One dependency reads it: `app.predictions.dependencies.require_predictions_enabled`, attached once at the router (`APIRouter(prefix="/predictions", tags=["predictions"], dependencies=[...])`). Off, every route answers 404 `{"detail": "Not Found"}`, like an unknown path. Router dependencies run first, so the 404 precedes auth (no 401 reveals the route), body validation (a bad `side` is 404, not 422) and any session. Malformed JSON is still 422: the body is decoded before dependencies run. The routes stay in the OpenAPI schema either way.

Rollback: revert INFRA-012 and approve that deploy. That hides the `/predictions` routes and the pick UI, but shared posts keep their pick card: the feed's `pick_previews` (`POSTS-011`) is not behind the switch.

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

"Active" is `get_current_user`, "optional" `get_optional_current_user`; each route takes it as its `caller` parameter, typed by the local `Caller` Protocol (`id: int`), so the routes never import `app.users.models`. `season` is `^\d{4}-\d{2}$` wherever it is taken, and required only on `GET /games`. `board` defaults to `points` and `scope` to `global`; `period` (`month`, `season`) and `key` are required. `before_rank` and `next_before_rank` are an opaque keyset cursor (`PREDICTIONS-005` encodes it). Every status above is declared in `responses=`.

`/model` keeps its all-null stub body until `PREDICTIONS-010`; every other route is real (picks, reads and boards: [[0x09a-predictions-picks-and-reads]]).

**Board minimums** (ADR 0040 item 1): 15 settled picks for `points`/`month`, 50 for `points`/`season`, 10 disagreements for `beat_model`, 0 for any `following` board (`boards.py`: `MONTH_MINIMUM`, `SEASON_MINIMUM`, `BEAT_THE_MODEL_MINIMUM`).

## Schemas

`PickIn`, `PickOut`, `OurPredictionOut`, `PickPointsOut`, `CommunitySplitOut`, `PredictionGameOut`, `PredictionGamesOut`, `MyPickOut`, `MyPicksOut`, `VsModelOut`, `PickRecordOut`, `PredictionBoardUserOut`, `PredictionBoardEntryOut`, `PredictionBoardMeOut`, `PredictionModelRowOut`, `PredictionBoardOut`, `CalibrationBinOut`, `BacktestOut`, `LiveRecordOut`, `PredictionModelOut`. `tests/predictions/test_contract.py` pins each one's fields.

- Names are prefixed where a short name would collide with an events component (`LeaderBoardOut`, `RecordOut`, `GameOut`); a duplicate would make FastAPI emit `app__predictions__schemas__X` into the generated types.
- `MyPickOut.picked_team` and `opponent` reuse `app.events.schemas.TeamRefOut`; `PredictionBoardUserOut` reuses `app.users.schemas.AvatarInnerColor` and `AvatarOuterColor`. Importing another module's schemas is allowed; its models are not.
- Probabilities (`home_win_prob`, `model_prob`), the community shares (0..1) and every `accuracy` are JSON numbers rounded to 4 decimal places at validation, never `Decimal` strings (the tables store `numeric(5,4)`).

## Schema, the prediction freeze and account deletion

The six tables, their constraints and indexes, the `model_predictions` trigger and `remove_account_predictions` are in [[0x09a-predictions-schema]].

## Picks (`PREDICTIONS-003`)

In [[0x09a-predictions-picks-and-reads]].

## Settlement (`PREDICTIONS-004`)

**The CLI**, in this order: `with settlement.locked(session): result = settlement.run(session); session.commit()`, then `settlement.publish(result, bus)` after the block. [The batch](#the-batch) holds the lock through publish and `run_model_step`. `run` takes no lock, does not commit and publishes nothing.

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

## The batch

`batch_handler.handler` reads only `detail-type` from each SQS record's JSON body. EventBridge sends `SportsDataLoaded` with source `fanwire` and detail `{seasons, source, games_written, published_at}`. The daily 15:00 UTC schedule sends `{"detail-type": "PredictionsDailyRun", "source": "fanwire", "detail": {}}`.

With any valid records, the batch runs once even with `PREDICTIONS_ENABLED` off. It holds the settlement lock across settle, commit, publish and `run_model_step(session)` (a no-op until PREDICTIONS-009). `PostEventBus` sends one `PicksSettled` per changed user with `user_id`, latest `season`, `won`, `lost`, `voided`, net ledger `points`, ascending `voided_nba_game_ids` and `published_at`.

`batchItemFailures` lists invalid records by `messageId` as `itemIdentifier`. Lock contention also fails all valid records for redelivery after the visibility timeout, as do settlement and hook errors. With no valid records, no run starts. Settlement errors roll back. Hook errors preserve committed picks and published events. Publish errors log "PicksSettled was not published" with the exception type, then continue publishing for other users. The run emits `PicksSettledPublishFailed` (Fanwire/Predictions, Count, zero on a clean run). A completed run logs "settled {won + lost} picks, {voided} voided" once.

**Wiring** (`INFRA-011`). `PredictionsRule` (`Fanwire-Messaging`, on `PostEventBus`, detail-type `SportsDataLoaded` only) and `PredictionsDailyRunSchedule` (default bus, `cron(0 15 * * ? *)`, ADR 0040 item 5) both target `PredictionsQueue`: visibility 1800 s, `maxReceiveCount` 5 to its DLQ, the CMK, and a DLQ-depth alarm. The `PredictionsBatch` function (`Fanwire-App`, shared image, in the VPC, 300 s, 1024 MB, runtime database secret, `POST_EVENT_BUS_NAME`) reads it through `PredictionsTrigger`: batch 10, `ReportBatchItemFailures`, `maxConcurrency` 2 and no reserved concurrency (ADR 0046 item 5; the lock stops overlapping runs). Its role adds `ConsumePredictions` and `PublishDomainEvents` to the database function's five statements. Errors and Throttles alarm like every function.

## Reads and boards (`PREDICTIONS-005`)

In [[0x09a-predictions-picks-and-reads]].

## Dev forecasts (`PREDICTIONS-011`)

Until `PREDICTIONS-009`, `backend-dev` gets forecasts from `scripts/seed_dev_predictions.py` ([[wiki/GeneralContext/Decisions/0049-predictions-ui-first|ADR 0049]] items 2, 8), rerun daily like `settle`: a forecast must exist before tip-off.

- It refuses ("refusing to run", exit 1) unless `ENVIRONMENT` is exactly `development` or `perf`, before connecting.
- It features one `live` model, `dev-fixture`, unless another model is featured: then it writes nothing and exits 1 ("already featured").
- With `now` the database's `now()`, it forecasts each `upcoming_games(now, now + 7 days)` game with `now < lock_at(game)`: `home_win_prob` 0.56 ± 0.19 hashed from `nba_game_id` (`fixture_probability`), clamped to 0.25–0.75. It inserts, refreshes changed open rows, skips frozen ones, and prints one JSON line of counts.
- **`--unfeature`** (featured false, status `retired`) must run in a dev database before `PREDICTIONS-009`'s migration features `elo-mov-1`, or `ux_prediction_models_featured` fails it. Or `docker compose down`: dev Postgres has no volume.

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

## Connection rule

No file under `app/predictions/` imports `app.events.models`, `app.users.models`, `app.posts.models`, `app.media.models` or `app.notifications.models`. `tests/predictions/test_boundary.py` reads the package's import lines to pin it, for every later unit. Game data comes through `app.events.service`'s read interface (`EVENTS-023`), users through `app.users.service` (`USERS-012`).

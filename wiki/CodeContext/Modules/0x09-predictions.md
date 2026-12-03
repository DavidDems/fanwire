---
type: reference
---

# 0x09 — Predictions

**Agent-facing.** Current-state only. Module boundaries and the connection rule are in [[0x00-architecture]]. The decisions are [[wiki/GeneralContext/Decisions/0037-predictions-module-and-batch-lambda|ADR 0037]] (the module and the switch), [[wiki/GeneralContext/Decisions/0038-picks-scoring-and-leaderboards|ADR 0038]] (picks, scoring, boards) and [[wiki/GeneralContext/Decisions/0040-predictions-track-answers|ADR 0040]] (the human's answers).

`predictions/` locks NBA winner picks at tip-off, settles points and serves boards. Route and schema name changes require Director review.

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

`/model` keeps its all-null stub body until `PREDICTIONS-010`; every other route is real (picks below, reads and boards after settlement).

**Board minimums** (ADR 0040 item 1): 15 settled picks for `points`/`month`, 50 for `points`/`season`, 10 disagreements for `beat_model`, 0 for any `following` board (`boards.py`: `MONTH_MINIMUM`, `SEASON_MINIMUM`, `BEAT_THE_MODEL_MINIMUM`).

## Schemas

`PickIn`, `PickOut`, `OurPredictionOut`, `PickPointsOut`, `CommunitySplitOut`, `PredictionGameOut`, `PredictionGamesOut`, `MyPickOut`, `MyPicksOut`, `VsModelOut`, `PickRecordOut`, `PredictionBoardUserOut`, `PredictionBoardEntryOut`, `PredictionBoardMeOut`, `PredictionModelRowOut`, `PredictionBoardOut`, `CalibrationBinOut`, `BacktestOut`, `LiveRecordOut`, `PredictionModelOut`. `tests/predictions/test_contract.py` pins each one's fields.

- Names are prefixed where a short name would collide with an events component (`LeaderBoardOut`, `RecordOut`, `GameOut`); a duplicate would make FastAPI emit `app__predictions__schemas__X` into the generated types.
- `MyPickOut.picked_team` and `opponent` reuse `app.events.schemas.TeamRefOut`; `PredictionBoardUserOut` reuses `app.users.schemas.AvatarInnerColor` and `AvatarOuterColor`. Importing another module's schemas is allowed; its models are not.
- Probabilities (`home_win_prob`, `model_prob`), the community shares (0..1) and every `accuracy` are JSON numbers rounded to 4 decimal places at validation, never `Decimal` strings (the tables store `numeric(5,4)`).

## Schema, the prediction freeze and account deletion

The six tables, their constraints and indexes, the `model_predictions` trigger and `remove_account_predictions` are in [[0x09a-predictions-schema]].

## Picks (`PREDICTIONS-003`)

**Scoring** (`scoring.py`, Strategy, ADR 0038 item 2). `ScoringRule.points_if_correct(p: Decimal | None) -> int`; `FlatPlusUpsetBonus` gives 10, plus `round(20 × (0.5 − p))` half up, capped at 10, when `p < 0.5`; 10 when `p` is `None` or `p ≥ 0.5`. `p` outside 0..1 is `ValueError`, a float `TypeError`. Callers use the one instance `SCORING_RULE`. Pinned: 0.4751 → 10, 0.4750 → 11, 0.4250 → 12, 0.2500 → 15, 0.1000 → 18, 0.0251 → 19, 0.0250 → 20.

**The lock** (ADR 0039 item 2). `service.lock_at(game)` takes any of `FinalOutcome`, `ScheduledOutcome` or `UpcomingGame` and returns its `starts_at`: for a time-TBD game, 00:00 US Eastern on its date (2027-03-14 → 05:00Z, 2027-11-07 → 04:00Z).

**`PUT /picks/{nba_game_id}`**, in order: an unknown game (absent from `game_outcomes`) 404 "Game not found"; a final game 409 `pick_locked`, whatever the schedule says; an undecided team 409 `teams_not_decided`; over the limit 429 "pick rate limit exceeded"; then **one statement** writes it, `INSERT … SELECT … WHERE now() < :lock_at ON CONFLICT (user_id, nba_game_id) WHERE status <> 'void' DO UPDATE … WHERE picks.status = 'open' AND now() < :lock_at RETURNING …`, against the database clock (`created_at` and `updated_at` are `now()`). No row written is 409 `pick_locked`. The stored `model_prediction_id` and `model_prob` come from the featured model's non-void prediction (`home_win_prob`, or `1 − p` for away), and `points_if_correct` is `SCORING_RULE` of it, so 10 with no prediction. `game_date` is the Eastern date of the lock. A re-pick keeps the pick's id. A void pick leaves room for a new row (the unique index is partial).

**`DELETE /picks/{nba_game_id}`**: 404 unknown; 409 final; otherwise one `DELETE … WHERE status = 'open' AND now() < :lock_at` hard-deletes the open pick, 204. Deleting nothing is 204 before the lock and 409 `pick_locked` at or after it (one more `SELECT now() >= :lock_at`; the race between the two only flips a no-op's answer). Not rate-limited.

**The limiter** (`rate_limit.py`, ADR 0040 item 3): `PickRateLimiter` (ABC), `PickCountRateLimiter(session, per_hour)` and `FakePickRateLimiter`, wired by `dependencies.get_pick_rate_limiter` from `Settings.pick_rate_limit_per_hour` (`PICK_RATE_LIMIT_PER_HOUR`, default 300). One statement counts the caller's picks with `updated_at > now() - interval '1 hour'`, any status, over `ix_picks_user_id_updated_at`. **Accepted gap:** it counts pick rows touched in the hour, not writes, so churn on one game is left to WAF and the stage throttle; it stops the bot that picks hundreds of games.

## Settlement (`PREDICTIONS-004`)

`run(session)` decides picks and predictions. The caller locks and commits, then publishes.

**The lock.** `locked(session)` takes `PREDICTIONS_LOCK_KEY = 8_315_402_771_010` with `pg_try_advisory_lock` on a separate engine connection, so it survives commits. It releases in `finally` or on process death. Contention raises `SettlementLocked` immediately. `tests/test_lock_keys.py` checks key uniqueness.

**Scope.** All open picks and predictions, plus won/lost picks and final predictions from the last `RECHECK_DAYS = 14` US Eastern days inclusive (pick `game_date` or prediction tip-off). `recheck_season` adds all such rows in that season. One `SELECT now()` and one `game_outcomes` call per pass. Decided rows are re-read `FOR UPDATE` and decided again to serialize with pick writes. Statement count stays fixed as picks grow.

**Decisions per game.**
- A final with the picked team on the picked side settles the pick as won or lost by that side's score. A prediction requires both teams to match and moves from open to final with `home_won`.
- A team mismatch or tie voids the row. An absent game or a scheduled game at or after `lock_at + Settings.prediction_void_after_hours` (`PREDICTION_VOID_AFTER_HOURS`, default 96, ADR 0048 item 5) voids open rows. The setting is read each run. Settled picks and final predictions stay as they are for absent or scheduled games. Void picks stay out of scope.
- A corrected final can reverse a won/lost pick. Corrections to a final prediction's teams or winner void it and keep `home_won` under the freeze trigger.

**The ledger.** For each changed pick, target `points_if_correct` if won, otherwise 0. Insert any difference from its ledger sum as one award or reversal with the pick's season, `game_date` and `created_at = now()`. Status changes set `settled_at = now()` and leave `updated_at` for the pick limiter.

**The result.** `SettlementResult` reports `picks_won`, `picks_lost` and `picks_voided` (transitions into each status, including corrections), `picks_corrected` (won ↔ lost), `ledger_entries`, `predictions_final` and `predictions_void`. `users` holds one `UserSettlement` per user with a changed pick. `publish(result, bus)` logs publish exceptions by type and returns the number published.

**The CLI.** `python scripts/predictions_run.py settle [--recheck-season YYYY-YY]` builds its session from settings, locks, runs, commits, unlocks and publishes through `get_event_bus()`. Success prints one JSON object and exits 0. A held lock prints "already running" to stderr and exits 1. Other errors are redacted and exit 1. Unknown commands exit 2.

## The batch

`batch_handler.handler` reads only `detail-type` from each SQS record's JSON body. EventBridge sends `SportsDataLoaded` with source `fanwire` and detail `{seasons, source, games_written, published_at}`. The daily 15:00 UTC schedule sends `{"detail-type": "PredictionsDailyRun", "source": "fanwire", "detail": {}}`.

With any valid records, the batch runs once even with `PREDICTIONS_ENABLED` off. It holds the settlement lock across settle, commit, publish and `run_model_step(session)` (a no-op until PREDICTIONS-009). `PostEventBus` sends one `PicksSettled` per changed user with `user_id`, latest `season`, `won`, `lost`, `voided`, net ledger `points`, ascending `voided_nba_game_ids` and `published_at`.

`batchItemFailures` lists invalid records by `messageId` as `itemIdentifier`. Lock contention also fails all valid records for redelivery after the visibility timeout, as do settlement and hook errors. With no valid records, no run starts. Settlement errors roll back. Hook errors preserve committed picks and published events. Publish errors log "PicksSettled was not published" with the exception type, then continue publishing for other users. The run emits `PicksSettledPublishFailed` (Fanwire/Predictions, Count, zero on a clean run). A completed run logs "settled {won + lost} picks, {voided} voided" once.

## Reads and boards (`PREDICTIONS-005`)

`now()` is read once per request from the database; the void window is `Settings.prediction_void_after_hours`, as in settlement.

**Game states.** `open` (not final, `now() < lock_at`), `locked` (not final, before `lock_at` + the void window), `void` (not final, after it), `settled` (final).

**`GET /games`** reads the window through `app.events.service.season_schedule`: an unknown season or team is 404, `date_from` after `date_to` 422. It returns the schedule's order and leaves out games with an undecided team. **`GET /games/{id}`** reads one game through `game_outcomes`; absent or undecided is 404. Each game carries:
- `our_prediction`: the featured model's non-void prediction, or null;
- `points_if_correct`: `SCORING_RULE` at p for home and 1 − p for away (10 and 10 without a prediction);
- `my_pick`: the caller's non-void pick, null for a guest;
- `community`: null before the lock; after it, `{home_share, away_share, picks}` over the non-void picks of active users (`inactive_user_ids` leaves out deactivated accounts), shares rounded to 4 places, and null at 0 picks.

**`GET /me/picks`**: the caller's picks, newest id first, 25 a page. `state=open` is status open; `settled` is won, lost or void. `before_id` pages, and `next_before_id` is null on the last page. The team refs come from one `game_outcomes` call per page. A pick whose game is gone has null refs and `lock_at` at 00:00 US Eastern on its `game_date`.

**`GET /users/{id}/record`**: 404 for an unknown or deactivated user (`get_public_profiles`). It counts settled picks only: won, lost, voided, points (the ledger's sum, filtered by `season` too), accuracy won/(won + lost) or null, and `vs_model` over picks with `model_prob < 0.5`.

**Boards** (`boards.py`), one rows statement:
- `points` ranks by the ledger's sum in the period.
- `beat_model` ranks by won − lost over settled picks with `model_prob < 0.5` (no prediction, or exactly 0.5, does not count). It is season-only: a month is 422 `beat_model_is_season_only`.
- A month key is `YYYY-MM` over game dates, filtered on its season (August starts one) so the indexes serve it. A season key is `YYYY-YY` with consecutive years. A malformed key is 422 `bad_key`.
- **Global** lists active users with a verified email (`verified_user_ids`) who meet the minimum. **Following** lists the viewer and `active_followed_user_ids`, with no minimum and no email rule; a guest gets 401 `sign_in_required`.
- The filter runs **before** ranking, so a hidden user holds no rank. Ranks are competition ranks on points (1, 2, 2, 4).
- Order is points, then accuracy (rounded to 4, null last), then the case-folded username, then the id. Never time.
- 50 a page. `next_before_rank` is the URL-safe, unpadded base64 of the compact JSON `[points, accuracy4, username_cf, user_id]`. The next page is the rows after that key, so a tie split across pages keeps its rank and no row repeats. A cursor that does not decode is 422 `bad_cursor`.
- `me` (null for a guest) is computed whether or not the viewer qualifies, with `picks_to_qualify` = max(0, minimum − settled picks) and `needs_verified_email`. `model_row` is null until `PREDICTIONS-010`.

**Hidden open picks** (ADR 0040 item 4): an open pick shows only in its owner's `my_pick` and `/me/picks`, and in `community` after the lock. Boards and records count won and lost picks only.

**Statement counts** are fixed per request: `/games` is the same for 1 game and 30 (signed in adds at most the one my-picks statement), and `/leaderboards` the same for 3 qualifying users and 60. `tests/predictions/test_statement_counts.py` pins them.

**Measured** (`scripts/measure_predictions_boards.py`, 2026-11-30): 10,000 users (90 % verified, 50 follows each), 1,000,000 settled picks and 520,000 ledger rows, seeded in 141 s. 50 warm calls each, on an i5-1145G7 with 7.7 GB RAM, Postgres 18 in Docker:

| Board | p50 | p95 |
|---|---|---|
| points/month/global | 182 ms | 224 ms |
| points/season/global | 321 ms | **392 ms** |
| beat_model/season/global | 284 ms | **363 ms** |
| points/month/following | 12 ms | 15 ms |

**Over budget:** the two season boards pass ADR 0038's 300 ms. The human decided on 2026-11-30 to record this and finish the unit; materializing the season boards is a follow-up unit. On the season board the rows statement is about 165 ms, `verified_user_ids` with ~10,000 ids about 50 ms, and fetching and sorting in Python 60–75 ms.

## Dev forecasts (`PREDICTIONS-011`)

Until `PREDICTIONS-009`, `backend-dev` gets forecasts from `scripts/seed_dev_predictions.py` ([[wiki/GeneralContext/Decisions/0049-predictions-ui-first|ADR 0049]] items 2, 8), rerun daily like `settle`: a forecast must exist before tip-off.

- It refuses ("refusing to run", exit 1) unless `ENVIRONMENT` is exactly `development` or `perf`, before connecting.
- It features one `live` model, `dev-fixture`, unless another model is featured: then it writes nothing and exits 1 ("already featured").
- With `now` the database's `now()`, it forecasts each `upcoming_games(now, now + 7 days)` game with `now < lock_at(game)`: `home_win_prob` 0.56 ± 0.19 hashed from `nba_game_id` (`fixture_probability`), clamped to 0.25–0.75. It inserts, refreshes changed open rows, skips frozen ones, and prints one JSON line of counts.
- **`--unfeature`** (featured false, status `retired`) must run in a dev database before `PREDICTIONS-009`'s migration features `elo-mov-1`, or `ux_prediction_models_featured` fails it. Or `docker compose down`: dev Postgres has no volume.

## Connection rule

No file under `app/predictions/` imports `app.events.models`, `app.users.models`, `app.posts.models`, `app.media.models` or `app.notifications.models`. `tests/predictions/test_boundary.py` reads the package's import lines to pin it, for every later unit. Game data comes through `app.events.service`'s read interface (`EVENTS-023`), users through `app.users.service` (`USERS-012`).

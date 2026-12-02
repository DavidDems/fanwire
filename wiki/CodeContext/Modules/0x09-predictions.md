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
| `service.py` | `PREDICTIONS-002`, `-003`, `-005`, `POSTS-011` | account removal, picks, reads, the pick link for posts ([[0x09a-predictions-schema]]) |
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

"Active" is `get_current_user`, "optional" `get_optional_current_user`; each route takes it as its `caller` parameter, typed by the local `Caller` Protocol. `season` is `^\d{4}-\d{2}$` wherever it is taken, and required only on `GET /games`. `board` defaults to `points` and `scope` to `global`; `period` (`month`, `season`) and `key` are required. `before_rank` and `next_before_rank` are an opaque keyset cursor (`PREDICTIONS-005` encodes it). Every status above is declared in `responses=` now, so the later units don't change `backend/openapi.json`.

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

---
type: reference
---

# 0x09a — Predictions: picks and reads

**Agent-facing.** Part of [[0x09-predictions]] (the package, the switch, routes, schemas, settlement and the batch). Current-state only.


**Concurrent pick bound.** `tests/predictions/test_transactional_pick_limit.py` exercises the real API and limiter in disposable PostgreSQL: 20 same-user requests at a test-only threshold of five must accept exactly five rows, or one new row with four already recent. Accepted identities must match stored rows; rejection preserves picks, predictions, ledger and emitted events. Other users progress independently, and rollback releases serialization. Earlier overshoot measurements remain in the [production audit](../../GeneralContext/Architecture/production-security-cost-review.md); they describe the former implementation. This bound does not apply to posts, reports or uploads.

## Picks (`PREDICTIONS-003`)

**Scoring** (`scoring.py`, Strategy, ADR 0038 item 2). `ScoringRule.points_if_correct(p: Decimal | None) -> int`; `FlatPlusUpsetBonus` gives 10, plus `round(20 × (0.5 − p))` half up, capped at 10, when `p < 0.5`; 10 when `p` is `None` or `p ≥ 0.5`. `p` outside 0..1 is `ValueError`, a float `TypeError`. Callers use the one instance `SCORING_RULE`. Pinned: 0.4751 → 10, 0.4750 → 11, 0.4250 → 12, 0.2500 → 15, 0.1000 → 18, 0.0251 → 19, 0.0250 → 20.

**The lock** (ADR 0039 item 2). `service.lock_at(game)` takes any of `FinalOutcome`, `ScheduledOutcome` or `UpcomingGame` and returns its `starts_at`: for a time-TBD game, 00:00 US Eastern on its date (2027-03-14 → 05:00Z, 2027-11-07 → 04:00Z).

**`PUT /picks/{nba_game_id}`**, in order: an unknown game (absent from `game_outcomes`) 404 "Game not found"; a final game 409 `pick_locked`, whatever the schedule says; an undecided team 409 `teams_not_decided`; over the limit 429 "pick rate limit exceeded"; then **one statement** writes it, `INSERT … SELECT … WHERE now() < :lock_at ON CONFLICT (user_id, nba_game_id) WHERE status <> 'void' DO UPDATE … WHERE picks.status = 'open' AND now() < :lock_at RETURNING …`, against the database clock (`created_at` and `updated_at` are `now()`). No row written is 409 `pick_locked`. The stored `model_prediction_id` and `model_prob` come from the featured model's non-void prediction (`home_win_prob`, or `1 − p` for away), and `points_if_correct` is `SCORING_RULE` of it, so 10 with no prediction. `game_date` is the Eastern date of the lock. A re-pick keeps the pick's id. A void pick leaves room for a new row (the unique index is partial).

**`DELETE /picks/{nba_game_id}`**: 404 unknown; 409 final; otherwise one `DELETE … WHERE status = 'open' AND now() < :lock_at` hard-deletes the open pick, 204. Deleting nothing is 204 before the lock and 409 `pick_locked` at or after it (one more `SELECT now() >= :lock_at`; the race between the two only flips a no-op's answer). Not rate-limited.

**The limiter** (`rate_limit.py`, ADR 0040 item 3 and [ADR 0051](../../GeneralContext/Decisions/0051-track50-completion-and-overnight-authority.md)): `PickRateLimiter` (ABC), `PickCountRateLimiter(session, per_hour)` and `FakePickRateLimiter`, wired by `dependencies.get_pick_rate_limiter` from `Settings.pick_rate_limit_per_hour` (`PICK_RATE_LIMIT_PER_HOUR`, default 300). A namespaced per-user transaction advisory lock precedes the count on the request session. A separate statement then counts `updated_at > now() - interval '1 hour'`, any status, over `ix_picks_user_id_updated_at`; READ COMMITTED sees transactions committed while waiting. The route writes and commits on that same session; commit, rollback or close releases the lock. Hash collisions conservatively make unrelated users wait. **Accepted gap:** this counts pick rows touched in the hour, not every write. Same-row churn and delete/re-pick semantics remain; WAF and the stage throttle still cover churn. No write-log quota or new schema is introduced.

## Reads and boards (`PREDICTIONS-005`)

`now()` is read once per request from the database; the void window is `Settings.prediction_void_after_hours`, as in settlement.

**Game states.** `open` (not final, `now() < lock_at`), `locked` (not final, before `lock_at` + the void window), `void` (not final, after it), `settled` (final).

**`GET /games`** reads the window through `app.events.service.season_schedule`: an unknown season or team is 404, `date_from` after `date_to` 422. It returns the schedule's order and leaves out games with an undecided team. **`GET /games/{id}`** reads one game through `game_outcomes`; absent or undecided is 404. Each game carries:
- `our_prediction`: the featured model's non-void prediction, or null;
- `points_if_correct`: `SCORING_RULE` at p for home and 1 − p for away (10 and 10 without a prediction);
- `my_pick`: the caller's non-void pick, null for a guest;
- `community`: null before the lock; after it, `{home_share, away_share, picks}` over the non-void picks of active users (`inactive_user_ids` leaves out deactivated accounts), shares rounded to 4 places, and null at 0 picks.

**`GET /me/picks`**: the caller's picks, newest id first, 25 a page. `state=open` is status open; `settled` is won, lost or void. `before_id` pages, and `next_before_id` is null on the last page. The team refs come from one `game_outcomes` call per page. A pick whose game is gone has null refs and `lock_at` at 00:00 US Eastern on its `game_date`.

**`GET /users/{id}/record`**: 404 for an unknown or deactivated user (`get_public_profiles`). It counts settled picks only: won, lost, voided, points (the ledger's sum, filtered by `season` too), accuracy won/(won + lost) or null, and `vs_model` `{won, lost, model_won, model_lost}`, the user's record and our prediction's over the same picks (`HAS_PREDICTION`, `MODEL_WON` in `service.py`, shared with the board below).

**Boards** (`boards.py`), one rows statement:
- `points` ranks by the ledger's sum in the period.
- `beat_model` ranks by the user's wins minus our prediction's over the same settled picks, agreed or not ([[wiki/GeneralContext/Decisions/0060-open-rankings-and-beat-the-model|ADR 0060]]). Only picks with a `model_prob` count. The model's side is the one above 0.5, or home at exactly 0.5. Each row carries `model_won` and `model_lost` (null on `points`). It is season-only: a month is 422 `beat_model_is_season_only`.
- A month key is `YYYY-MM` over game dates, filtered on its season (August starts one) so the indexes serve it. A season key is `YYYY-YY` with consecutive years. A malformed key is 422 `bad_key`.
- **Global** lists every active user (`inactive_user_ids` leaves out the rest) with a won or lost pick in the period; **Following** the viewer and `active_followed_user_ids`, the same way. No minimum and no email rule. A guest on Following gets 401 `sign_in_required`.
- The filter runs **before** ranking, so a hidden user holds no rank. Ranks are competition ranks on points (1, 2, 2, 4).
- Order is points, then accuracy (rounded to 4, null last), then the case-folded username, then the id. Never time.
- 50 a page. `next_before_rank` is the URL-safe, unpadded base64 of the compact JSON `[points, accuracy4, username_cf, user_id]`. The next page is the rows after that key, so a tie split across pages keeps its rank and no row repeats. A cursor that does not decode is 422 `bad_cursor`.
- `me` (null for a guest) is the viewer's row on whatever page it falls; with no counted pick it is zeros with a null `rank`. `model_row` is described below.
- **The ghost row** (`PREDICTIONS-010`, `boards._model_row`), on `board=points` only: the featured model's `final` predictions in the period, as a player who picked every game. It takes home when the stored `home_win_prob >= 0.5` (compared on the `Decimal`), else away; it won when that side won; its points are `ScoringRule.points_if_correct` at that side's own p, which is always ≥ 0.5, so it never earns an upset bonus. A month is the US Eastern date of `tipoff_at` (a `tipoff_at` range from 00:00 ET on the 1st), a season the row's `season`. `accuracy` is won / (won + lost), null at 0. It is never an entry, moves no rank and shows with no entries too; a featured model with nothing in the period gets a zero row. Null on Beat the model and with no featured model. One grouped statement.

**Hidden open picks** (ADR 0040 item 4): an open pick shows only in its owner's `my_pick` and `/me/picks`, and in `community` after the lock. Boards and records count won and lost picks only.

**The model record** (`PREDICTIONS-010`, `model_record.py`): `GET /predictions/model` (guests too) answers the featured model's `key`, `name`, `description`, `mov_formula_verified` (from its `params`) and two records, never merged ([[wiki/GeneralContext/Decisions/0039-our-prediction-disclosure-and-immutability|ADR 0039]] items 3–4). `backtest` is its latest `prediction_backtests` row by `ran_at`, null when none. `live` counts only its `final` predictions with `home_won` set (never `open` or `void`), scored by `app.predictions.metrics`: `games`, `won` (half for a 0.5 forecast), `accuracy`, `brier`, the 9 bins, `small_sample` true under 100 games, and `since`, the earliest `computed_at` of any of its predictions (the page shows its Eastern date). An empty bin is served with `n` 0 and both means 0.0 (stored as null); the page shows "–". No featured model: every field null. Three statements whatever the number of predictions. `this_season` (ADR 0059) is the live record of the newest season the model has predicted, alone: `{season, games, won, accuracy, calibration, small_sample}`, zero games from that season's first open prediction, null before any prediction; it comes from the same statements.

**Season ratings** (`FRONTEND-080`, `ratings.py`): `GET /predictions/seasons/{season}/ratings` (guests too; season `^\d{4}-\d{2}$`) answers `{model_key, season, teams: [{team_id, rating}]}` for the featured model: each team's latest `team_ratings.rating_after` in that season (by `game_date`, then `nba_game_id`), rounded to a whole number; Elo needs no rescaling. No rows: `teams: []`; no featured model: also `model_key` null. Two statements (the model, then one `DISTINCT ON`) whatever the number of teams. Stats joins it to the standings by team id, since `events/` may not read predictions' tables.

**Statement counts** are fixed per request: `/games` is the same for 1 game and 30 (signed in adds at most the one my-picks statement), and `/leaderboards` the same for 3 users and 60 (the ghost row adds one on points boards). `tests/predictions/test_statement_counts.py` pins them.

**Measured** (`scripts/measure_predictions_boards.py`, 2026-11-30): 10,000 users (90 % verified, 50 follows each), 1,000,000 settled picks and 520,000 ledger rows, seeded in 141 s. 50 warm calls each, on an i5-1145G7 with 7.7 GB RAM, Postgres 18 in Docker:

| Board | p50 | p95 |
|---|---|---|
| points/month/global | 182 ms | 224 ms |
| points/season/global | 321 ms | **392 ms** |
| beat_model/season/global | 284 ms | **363 ms** |
| points/month/following | 12 ms | 15 ms |

**Over budget:** the two season boards pass ADR 0038's 300 ms. The human decided on 2026-11-30 to record this and finish the unit; materializing the season boards is a follow-up unit. On the season board the rows statement is about 165 ms, `verified_user_ids` with ~10,000 ids about 50 ms, and fetching and sorting in Python 60–75 ms.

**After ADR 0060** (2026-12-25; every user listed, no email check), on 3,000 users and 300,000 picks, same database, old code then new, p95: points/month/global 157 to 78 ms, points/season/global 170 to 113 ms, beat_model/season/global 148 to 117 ms, points/month/following 22 to 28 ms. The 10,000-user table above was not measured again.

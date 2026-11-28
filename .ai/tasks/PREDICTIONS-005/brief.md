# PREDICTIONS-005: the reads and the leaderboards

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Track 39 deliverable 6. Everything the pick UI (track 42) and the Rankings
page (track 43) read. Boards are computed on read in plain Postgres
(ADR 0038 Consequences): a table waits for a measured slow query, and this
unit takes the measurement.

## Design

### Cross-module reads (no SQL across modules)

| Need | Call |
|---|---|
| a season's games in a window | `app.events.service.season_schedule` (4 statements) |
| one game, or a page of picks' games | `game_outcomes` (2), from `EVENTS-023` |
| deactivated accounts (community split) | `inactive_user_ids` (1), `USERS-012` |
| verified, active accounts (global boards) | `verified_user_ids` (1), `USERS-012` |
| the following scope | `active_followed_user_ids` (1), existing |
| names and avatars of a page | `get_public_profiles` (1), existing |

`GET /games` uses `season_schedule`, not `upcoming_games` as brief 39's design
note suggests: the route takes a season and a window that can include played
games (locked, settled and void states), which `upcoming_games` excludes,
and `season_schedule` takes exactly this route's filters. Predictions,
picks and community counts are then joined in memory by `nba_game_id`, one
statement each, whatever the window.

### Boards (`boards.py`)

Constants: `MONTH_MINIMUM = 15`, `SEASON_MINIMUM = 50`,
`BEAT_THE_MODEL_MINIMUM = 10`, `PAGE_SIZE = 50`.

The global points board for a season, one statement:

```sql
WITH rec AS (
  SELECT user_id,
         count(*) FILTER (WHERE status = 'won')  AS won,
         count(*) FILTER (WHERE status = 'lost') AS lost
  FROM picks
  WHERE season = :season AND status IN ('won', 'lost')
  GROUP BY user_id
  HAVING count(*) >= :minimum
), pts AS (
  SELECT user_id, sum(delta) AS points
  FROM points_ledger WHERE season = :season
  GROUP BY user_id
)
SELECT rec.user_id, coalesce(pts.points, 0), rec.won, rec.lost
FROM rec LEFT JOIN pts USING (user_id)
```

- A month adds `game_date >= :first AND game_date < :next_first` to both, and
  still filters on the month's season so `ix_picks_season_game_date_settled`
  and `ix_points_ledger_season_game_date_user_id` serve it: a month's season
  is `YYYY-(YY+1)` from August on, else `(YYYY-1)-YY`.
- Beat the model adds `model_prob < 0.5` to `rec`, has no `pts`, and its
  score is `won - lost`.
- Following replaces `HAVING` with `user_id = ANY(:ids)` (the viewer plus
  `active_followed_user_ids`).
- Then, in Python: keep `verified_user_ids(candidates)` (global), sort by the
  key below, assign ranks over the whole filtered list (a user left out must
  not hold a rank), cut the page after the cursor, `get_public_profiles` for
  the page and the viewer. The viewer's own row is one more statement without
  `HAVING` when they are not in the list.

Sort key: `(-points, -(accuracy or -1), username.casefold(), user_id)`;
rank = 1 + the number of rows with more points.

### The cursor

`next_before_rank` is
`base64.urlsafe_b64encode(json.dumps([points, accuracy4, username_cf, user_id], separators=(",", ":")).encode()).rstrip(b"=")`.
Decode by re-padding; any failure is 422 `bad_cursor`. Rows after the
cursor's sort key form the next page. Keyset rather than a position, so a
settlement run between two page loads shifts nothing already shown, and a
tie at the boundary keeps its shared rank on both pages.

### The measurement

`scripts/measure_predictions_boards.py`, the `seed_perf.py` pattern:
fail closed on `ENVIRONMENT`, its own id range (clear of `seed_perf.py`'s
9,000,000,000–9,199,999,999 and the scale generator's 9,200,000,000+),
bulk `INSERT ... SELECT generate_series` writes, `ANALYZE`, then
`time.perf_counter()` around the boards service calls. About 1,000,000 picks
and ~550,000 ledger rows. Run it in `backend-dev` (or the perf profile's
Postgres) and record the numbers. ADR 0038 / brief 39's threshold: if p95
passes 300 ms, stop and report; the Director decides on a materialized table.

## Traps

- **Ranks after filtering.** Filter by email and active state before ranking,
  or a hidden user leaves a gap in the ranks.
- **`IN` with 10,000 ids** to `verified_user_ids`: measure it as part of the
  board; if it dominates, say so in the PR rather than querying `users` from
  predictions.
- **Hidden open picks**: nothing but `my_pick`, `/me/picks` and post-lock
  community reads an open pick. Boards and the record count settled picks
  only, so they hide open ones by construction; test it anyway.
- **`now()` from the database** for the game states (one `SELECT now()`), so
  the fixed test clock drives them as it drives the lock.
- `accuracy` and shares are floats rounded to 4 places in the API.
- Roles: tests `test_agent`; predictions code and the script `code_agent`;
  `0x09` `context_maintainer`.

## Director follow-ups

- `business-rules.md` gains a "Predictions" section (minimums, the verified
  email for global boards, visibility after the lock, ranks).

# PREDICTIONS-004: settlement and `scripts/predictions_run.py settle`

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Track 39 deliverable 5 (`39-predictions-data.md` "Settlement"). Picks become
won, lost or void from what the loader stored, points go into an append-only
ledger, and a rerun changes nothing. Track 40's batch (`PREDICTIONS-006`)
calls the same functions on every `SportsDataLoaded` and on the daily
schedule; here the CLI is the only caller.

## Design

### The interface (agreed with track 40's spec writer)

```python
PREDICTIONS_LOCK_KEY = 8_315_402_771_010
PICKS_SETTLED = "PicksSettled"
VOID_AFTER = timedelta(hours=settings.prediction_void_after_hours)  # 96 by default (ADR 0048 item 5)
RECHECK_DAYS = 14

class SettlementLocked(RuntimeError): ...

@contextmanager
def locked(session: Session) -> Iterator[None]: ...        # session-level, own connection

def run(session: Session, *, recheck_season: str | None = None) -> SettlementResult: ...

def publish(result: SettlementResult, bus: PostEventBus) -> int: ...
```

Every caller: `with locked(session): result = run(session); session.commit()`,
then `publish(result, bus)` after the block. `PREDICTIONS-009` adds its
forecasting step inside the same `with`, after the settlement commit.

### Why the lock is session-level on its own connection

The track-40 Director asked for the lock "on the same connection". A
transaction-level lock (`pg_try_advisory_xact_lock`) would be released by
the settlement commit, and `PREDICTIONS-009` must keep forecasting under it;
a session-level lock on the ORM session's connection would stay on a pooled
connection after that connection goes back to the pool. So `locked()` does
what `app/events/load_handler.py:146` `_load_lock` does: one dedicated
connection from `session.get_bind()`, `pg_try_advisory_lock`, unlock in
`finally`; a dying process drops it with the connection. The ORM session's
work runs on other connections and is unaffected.

The key follows `MIGRATION_LOCK_KEY = 8_315_402_771_001` and
`LOAD_LOCK_KEY = ..._002`. `..._010` leaves room for keys the results
scraper (`EVENTS-018`–`022`) may add; the source-scan test catches a clash.

### `run`, step by step

1. `now = SELECT now()` (the fixed clock in tests).
2. Read the in-scope picks and predictions (no lock) and their
   `nba_game_id`s; `game_outcomes(session, ids)` (2 statements).
3. Decide each game (criteria). `lock_at(outcome)` is `PREDICTIONS-003`'s.
4. For the games whose decision changes anything, re-read those picks and
   predictions `FOR UPDATE`, re-decide on the locked values.
5. `SELECT pick_id, sum(delta) FROM points_ledger WHERE pick_id = ANY(:ids)
   GROUP BY pick_id`; insert one row per pick whose sum differs from its
   target.
6. Update statuses (`settled_at = now()`), predictions' status and `home_won`.
7. Build the result. No commit.

Batch the statements (no per-pick query): the run's statement count should
not grow with the number of picks, though this unit pins only correctness.

### Choices the draft left open (settled here)

- **Which settled picks are re-checked.** Re-checking every settled pick
  forever grows without bound. A run re-checks the last 14 days; a human
  resolving an older `GameConflict` runs `settle --recheck-season`.
- **"one `PicksSettled` per user per run"** (ADR 0037): one entry per user,
  with `season` the latest among the changed picks. A run spanning two
  seasons does not happen in practice (games settle within days).
- **`final -> void` on a corrected prediction**, never a flipped `home_won`:
  the trigger allows only that, and it keeps a revised result out of the live
  record (PREDICTIONS-002 brief).
- A void pick is never re-decided. If the game comes back with a new date,
  the user picks again and a second row is written (PREDICTIONS-003).

## Traps

- **96 hours vs the Kaggle lag** (ADR 0048 item 5). Until the results
  scraper (`38`) is live, results arrive 24–48 h after a game. The trigger
  allows `final`→`void` but never `void`→`final`, so a game voided just before
  its late result lands would leave the live record for good. The window is
  therefore `Settings.prediction_void_after_hours`, default 96, not the
  draft's 48; a test pins the default and one overriding it.
- **`now()`, never `CURRENT_TIMESTAMP`**, and never write `updated_at` (the
  limiter counts it).
- **Decimal compare for teams is not needed; scores are ints.** A tie cannot
  happen in the NBA; treat `home_score == away_score` on a final as void
  defensively and test it.
- `publish` must never raise: the picks are committed, and track 40's batch
  reports per-record failures on its own.
- CLI tests run `main(["settle"])` in process with `DATABASE_URL` pointing at
  the test database (the `tests/test_seed_perf.py` pattern for scripts).
- Roles: tests `test_agent`; settlement, service and the script
  `code_agent`; `0x09` `context_maintainer`.

## Director follow-ups

- Once `38` is live, whether to shorten `prediction_void_after_hours` (a settings change, ADR 0048 item 5).

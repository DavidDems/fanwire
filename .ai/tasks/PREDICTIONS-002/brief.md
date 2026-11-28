# PREDICTIONS-002: tables, the tip-off trigger, the account-deletion hook

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Track 39 deliverable 3. The six tables of `39-predictions-data.md` "Tables",
settled to exact types and names, the trigger ADR 0039 demands ("the database
refuses the update, not only the code"), and the hook ADR 0046 item 4 adds to
the live account deletion (since 2026-11-26).

## Design

### Keys

- `nba_game_id` is a plain bigint, never an FK: `scheduled_games` rows are
  deleted when a season's file drops them (`0x02b` "The schedule"), and
  `games.id` exists only after the result.
- Teams and users are real FKs, written as bare strings so this module never
  imports another's models (0x00 "Mutual-FK pattern" explains why a bare
  string resolves: conftest and `alembic/env.py` import every model module).
- FK constraint names are Postgres's defaults (`picks_user_id_fkey`); the repo
  sets no naming convention on `Base`.

### ORM names

`ModelVersion` (not `PredictionModel`: that name is the Strategy interface of
`PREDICTIONS-007`, `app/predictions/forecasting/base.py`), `Backtest`,
`TeamRating`, `ModelPrediction`, `Pick`, `LedgerEntry`. Table names are the
draft's.

### Choices the draft left open (settled here)

- `team_ratings.rating_*` are `numeric(7,2)`: Elo ratings are ~1,200–1,800,
  and `PREDICTIONS-009` compares at that scale.
- `prediction_backtests`: `accuracy`/`brier` `numeric(5,4)`, `log_loss`
  `numeric(6,4)` (it can pass 1 on a bad model).
- `points_if_correct` is 10..20 by ADR 0038's rule, so a check pins it.
- `points_ledger.kind` follows the sign: an award is positive, a reversal
  negative, so a correction that turns a loss into a win writes an `award`.
- `picks.updated_at` has **no `onupdate`**. Only a pick write
  (`PREDICTIONS-003`) sets it, with `now()` in its statement. Settlement
  writes `status` and `settled_at` only. The 300/h limiter counts rows by
  `updated_at`, so a settlement that touched it would rate-limit a user for
  having many games settle at once.
- Two indexes beyond the draft: `ix_picks_user_id_updated_at` (the limiter)
  and `ix_picks_season_game_date_settled` (the boards, `PREDICTIONS-005`).
  `ix_points_ledger_pick_id` serves settlement's per-pick sums and deletion.

### The trigger

```sql
CREATE OR REPLACE FUNCTION model_predictions_guard() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    RAISE EXCEPTION 'model_prediction_locked: model_predictions row % is never deleted', OLD.id;
  END IF;
  IF OLD.tipoff_at > now() THEN
    RETURN NEW;
  END IF;
  IF (NEW.id, NEW.model_id, NEW.nba_game_id, NEW.season, NEW.home_team_id, NEW.away_team_id,
      NEW.tipoff_at, NEW.home_win_prob, NEW.expected_margin, NEW.expected_total,
      NEW.inputs, NEW.computed_at)
     IS DISTINCT FROM
     (OLD.id, OLD.model_id, OLD.nba_game_id, OLD.season, OLD.home_team_id, OLD.away_team_id,
      OLD.tipoff_at, OLD.home_win_prob, OLD.expected_margin, OLD.expected_total,
      OLD.inputs, OLD.computed_at) THEN
    RAISE EXCEPTION 'model_prediction_locked: row % froze at tip-off %', OLD.id, OLD.tipoff_at;
  END IF;
  IF NEW.status = OLD.status AND NEW.home_won IS NOT DISTINCT FROM OLD.home_won THEN
    RETURN NEW;
  END IF;
  IF (OLD.status = 'open'  AND NEW.status = 'final' AND NEW.home_won IS NOT NULL)
  OR (OLD.status = 'open'  AND NEW.status = 'void'  AND NEW.home_won IS NULL)
  OR (OLD.status = 'final' AND NEW.status = 'void'  AND NEW.home_won IS NOT DISTINCT FROM OLD.home_won) THEN
    RETURN NEW;
  END IF;
  RAISE EXCEPTION 'model_prediction_locked: row % cannot go from % to %', OLD.id, OLD.status, NEW.status;
END $$;

CREATE TRIGGER trg_model_predictions_guard
BEFORE UPDATE OR DELETE ON model_predictions
FOR EACH ROW EXECUTE FUNCTION model_predictions_guard();
```

- DELETE is refused always, not only after tip-off: a forecast row is record;
  before tip-off it is refreshed by upsert or voided, never removed.
  `DROP TABLE` (downgrade, `drop_all`) fires no row trigger.
- A corrected winner on a `final` prediction cannot flip `home_won`; it goes
  `final -> void` (`PREDICTIONS-004`). That is the only transition the rules
  leave, and it keeps a revised result out of the live record.
- No INSERT guard: "never written late" is the forecasting code's rule
  (`PREDICTIONS-009`), and fixtures for settlement and the record need past
  tip-offs.
- In `models.py`, keep the two statements as module constants and attach them
  with `event.listen(ModelPrediction.__table__, "after_create", DDL(...))`.
  `CREATE OR REPLACE` matters: `drop_all` drops the table and its trigger
  but not the function, and the next test's `create_all` recreates it. The
  migration copies the SQL text (a migration is frozen; never import app code
  into it).
- psycopg maps the default `RAISE` (SQLSTATE P0001) to an `InternalError`;
  tests catch `sqlalchemy.exc.DBAPIError` and check the message prefix.

### The fixed database clock (test helper, shared by 003–005)

`backend/tests/predictions/db_clock.py`:

```python
def install(engine) -> None:   # once per test schema, on a normal engine
    CREATE SCHEMA IF NOT EXISTS test_clock;
    CREATE TABLE IF NOT EXISTS test_clock.frozen (at timestamptz NOT NULL);
    CREATE OR REPLACE FUNCTION test_clock.now() RETURNS timestamptz
      LANGUAGE sql STABLE AS 'SELECT at FROM test_clock.frozen LIMIT 1';

def clock_engine(url) -> Engine:   # the engine the code under test uses
    return sqlalchemy.create_engine(
        url, connect_args={"options": "-c search_path=test_clock,pg_catalog,public"})

def set_clock(engine, instant: datetime) -> None:  # DELETE then INSERT one row
```

Postgres searches `pg_catalog` first only when the path does not name it;
naming it after `test_clock` makes every unqualified `now()` (in the code's
statements and in the trigger) resolve to `test_clock.now()`. Two rules
follow:

- **Create tables with a normal engine**, not the clock engine, or
  `CREATE TABLE` lands in `test_clock` (the first schema on the path).
- **Code must write `now()`**: `func.now()` renders `now()`;
  `CURRENT_TIMESTAMP` and `func.current_timestamp()` are SQL keywords that
  bypass the search path. Column `server_default=func.now()` was bound to
  `pg_catalog.now()` at `CREATE TABLE`, so defaults use the real clock; code
  that needs the fixed clock writes `now()` explicitly.

### The deletion hook

```python
def remove_account_predictions(session: Session, user_id: int) -> None:
    session.execute(delete(LedgerEntry).where(LedgerEntry.user_id == user_id))
    session.execute(delete(Pick).where(Pick.user_id == user_id))
```

`app/account_deletion.py:73` `_cleanup` gains the call between
`remove_account_posts` and `remove_account_user`. Ledger rows always belong to
the pick's owner, so deleting by `user_id` covers every row pointing at the
user's picks. No commit: `lifecycle.remove_local_data` owns the transaction.
Boards and the community split are read live, so nothing else changes.

## Traps

- Testcontainers can't start the Reaper on the Director's machine: CI's
  backend-test is the proof.
- The migration test pattern is `tests/test_migrations_username_lower.py`:
  `DROP SCHEMA public CASCADE` first, `command.upgrade(cfg, "head")`,
  `command.downgrade(cfg, "-1")`. Read the parent revision from
  `ScriptDirectory` rather than pinning a hash.
- `test_account_deletion_reconciliation.py`'s `lifecycle_case` builds the
  schema with `create_all`: the conftest import is what puts `picks` in it.
- **Track 40 note (not this unit):** `remove_account_posts` keeps a deleted
  user's posts that other authors' replies need. When `POSTS-011` adds
  `posts.linked_pick_id`, a kept post that links a pick would block this
  delete; that unit must clear the link (or the FK must be `ON DELETE SET
  NULL`).
- Roles: tests `test_agent`; models, service, `account_deletion.py`, env.py,
  the migration `code_agent`; `0x09` `context_maintainer`.

## Director follow-ups

None.

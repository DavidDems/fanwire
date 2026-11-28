# PREDICTIONS-003: picks, the tip-off lock, scoring and the write limit

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Track 39 deliverable 4. A user picks the winner of a coming game, can change
it until tip-off, and the pick's value is fixed when it is saved (ADR 0038
item 2). The lock is the abuse case that matters most: a pick after tip-off
(`39-predictions-design.md` "Abuse cases" 1). ADR 0039 item 2 puts it on the
server, against the database clock, in the statement that writes the pick.

## Design

### Scoring (Strategy, ADR 0038 Consequences)

```python
class ScoringRule(abc.ABC):
    @abc.abstractmethod
    def points_if_correct(self, p: Decimal | None) -> int: ...

class FlatPlusUpsetBonus(ScoringRule):
    def points_if_correct(self, p):
        if p is None:
            return 10
        if not isinstance(p, Decimal):
            raise TypeError("p must be a Decimal")
        if not Decimal(0) <= p <= Decimal(1):
            raise ValueError("p must be in [0, 1]")
        if p >= Decimal("0.5"):
            return 10
        bonus = (20 * (Decimal("0.5") - p)).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        return 10 + min(10, int(bonus))

SCORING_RULE: ScoringRule = FlatPlusUpsetBonus()
```

A later rule is a new class plus an ADR. `gof-patterns.md` Strategy gains
`ScoringRule` in a Director PR. The ghost row (`PREDICTIONS-010`) scores the
model's picks with the same instance.

### The lock

`lock_at(game)` is public because `PREDICTIONS-009` reuses it to skip games
past tip-off: it returns `game.starts_at` (EVENTS-023 already made a time-TBD
game's `starts_at` 00:00 Eastern on its date). Say in its docstring that the
TBD rule is ADR 0039's, so nobody "fixes" it.

The write, as `text()` or SQLAlchemy Core:

```sql
INSERT INTO picks (user_id, nba_game_id, season, game_date, picked_side, picked_team_id,
                   model_prediction_id, model_prob, points_if_correct, status, created_at, updated_at)
SELECT :user_id, :nba_game_id, :season, :game_date, :side, :team_id,
       :prediction_id, :model_prob, :points, 'open', now(), now()
WHERE now() < :lock_at
ON CONFLICT (user_id, nba_game_id) WHERE status <> 'void'
DO UPDATE SET picked_side = EXCLUDED.picked_side, picked_team_id = EXCLUDED.picked_team_id,
              model_prediction_id = EXCLUDED.model_prediction_id, model_prob = EXCLUDED.model_prob,
              points_if_correct = EXCLUDED.points_if_correct, updated_at = now()
WHERE picks.status = 'open' AND now() < :lock_at
RETURNING picks.*
```

- The `ON CONFLICT ... WHERE status <> 'void'` clause is how Postgres infers
  the partial unique index `ux_picks_user_game_live`; without the predicate
  it finds no matching index and raises.
- No row returned means the lock passed (or the pick was already settled):
  409 `pick_locked`, then commit nothing.
- The model prediction is read first (one statement: the featured model's
  non-void row for the game). Before tip-off it can still be refreshed; the
  value in force when the pick is saved is what counts (ADR 0038).
- `game_date` is `lock_at(outcome).astimezone(EASTERN).date()`, the period a
  board puts the pick in (ADR 0038 item 4).

### Check order and why

404 unknown game, 409 final (a played game is refused whatever the schedule
says), 409 `teams_not_decided`, 429, then the statement. The limiter comes
after the cheap refusals, as media's does after its 400.

### DELETE

A hard delete of the open row (no `withdrawn` status). `POSTS-011`
(track 40) makes `posts.linked_pick_id` `ON DELETE SET NULL` so a shared open
pick can still be withdrawn. Deleting nothing before the lock is 204: the end
state is what the caller asked for. To tell 409 from 204 when nothing was
deleted, one more `SELECT now() >= :lock_at`; the race between the two only
flips the answer for a no-op.

### The limiter (ADR 0040 item 3, "counted like posts")

The shape is `app/media/rate_limit.py`: an ABC, a fake, a counting class over
an index (`ix_picks_user_id_updated_at`, PREDICTIONS-002), wired in
`dependencies.py` from `Settings`. **Accepted gap:** it counts picks rows
touched in the last hour, not writes. Changing the same pick many times is
one row, and delete-then-repick keeps the count low. That stops the bot case
the limit exists for (picking hundreds of games an hour) and leaves churn on
one game to WAF (1,000 requests per IP per 5 minutes) and the stage throttle.
A true write count needs a log table, which the six-table design doesn't have.

## Traps

- **`now()`, never `CURRENT_TIMESTAMP`** in every statement, or the fixed
  test clock is bypassed (PREDICTIONS-002 brief, "The fixed database clock").
  Use the clock engine for the app's session in route tests and a normal
  engine for fixtures.
- **Never set `updated_at` anywhere but this write.** The limiter counts it.
- **Decimal in, float out.** Read `home_win_prob` as `Decimal`, compute
  `1 - p` in Decimal, store `numeric(5,4)`; convert to float only in `PickOut`.
- `game_outcomes` is the only read of the game; never import
  `app.events.models`. Fixtures may insert `games`/`scheduled_games` rows with
  the events models directly (tests are not bound by the module rule).
- 2027-11-07 belongs to the 2027-28 season; fixture rows just say so.
- Roles: tests `test_agent`; predictions code and settings `code_agent`;
  `0x09` `context_maintainer`.

## Director follow-ups

- `Standards/gof-patterns.md`: Strategy gains `ScoringRule`.
- `Standards/security.md` "User-generated content": the pick limit (300 an
  hour per user, 429) beside the post, report and upload limits.

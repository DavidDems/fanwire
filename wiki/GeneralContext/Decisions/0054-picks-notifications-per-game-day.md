---
type: decision
---

# 0054 - Picks notifications are per user per game day

Decision: 2026-12-17. The human's brief 52 decision 8. Changes the "one per user per run" of [ADR 0037](0037-predictions-module-and-batch-lambda.md), [ADR 0040](0040-predictions-track-answers.md) item 6 and [ADR 0048](0048-predictions-unit-spec-answers.md) item 9; every other item of theirs stands.

## Context

A settlement run can span several game days, and a corrected day is settled again. One notification per user per run mixed days together and gave the schedule link no day to open.

## Choice

1. **`PicksSettled` is published per user per game day** (`Pick.game_date`, the US Eastern day), and its detail carries `game_day` as an ISO date.
2. **A row carries its day**: `notifications.picks_day`, null on older rows and other types. A unique partial index on (`recipient_user_id`, `picks_day`) where `picks_day` is not null allows one row per user per day. Its predicate does not name the `picks_settled` label, because a from-scratch migration adds the label in the same transaction and Postgres refuses to use it there; only picks rows carry a day.
3. **The consumer upserts on that key.** A re-run of a corrected day overwrites the row's counts, points and void game id and clears `cleared_at`, so it shows again. An event with no `game_day` makes a row with `picks_day` null.

## Consequences

- The event carries only the picks that changed in that run, so a re-run (a correction, or a day whose games settle in separate runs) replaces the day's numbers with the changed picks' numbers, not the day's full totals. Fixing that means computing the totals from the day's settled picks, not from the event.
- The row is addressed to a day, so the frontend can link it to `/schedule?date=<day>`.

See [0x05-notifications](../../CodeContext/Modules/0x05-notifications.md) and [0x09-predictions](../../CodeContext/Modules/0x09-predictions.md).

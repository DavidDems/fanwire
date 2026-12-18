# EVENTS-027: data from 1979-80

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

The human wants Bird, Magic, Jordan and Olajuwon in Fanwire's all-time lists,
and the history in production before the Fanwire Rating is built (ADR 0058
items 5 and 7). 1979-80 is the first season of the three-point line.

## Design (settled here)

- **One constant.** `FIRST_SEASON_START` in `app/events/dataset.py` gates the
  loader, `schedule.py` and `load_handler`. Older schedule files don't exist,
  and a missing schedule is already "no schedule for that season".
- **elo-mov-1 is safe by construction.** `live.py` calls
  `final_games(session, REPLAY_FROM_SEASON)` with "2003-04", and seasons
  compare as text in season order. The tests pin that, because a change
  there would rewrite a public record (ADR 0039).
- **Timing.** Records and leaders read `player_game_stats` (about doubled)
  and the two totals tables. EVENTS-012 indexed every list over 300 ms on the
  perf profile, and this unit re-measures on the real full load. Brief 56's
  Director runs the load on the second machine; the unit's PR carries the
  numbers.
- **Not here:** the production load. The human runs it after deploy (brief
  55 deliverable 6).

# EVENTS-020: results scraper, the sweep runner

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Brief 38 deliverable 4 (ADR 0047). Decision 5 fixes the cadence: sweeps
every 30 minutes ET, weekdays 21:30–02:00, weekends 15:00–02:00, and a
re-check at 10:00 of the previous day's games. This unit turns the source
and writer of EVENTS-019 into a runnable CLI. It still sends nothing to AWS:
EVENTS-021 adds the schedule download and the upload, and EVENTS-022 adds
the load switch.

## Design (settled here)

- **The scheduler is dumb; the code decides.** The PC's Task Scheduler runs
  `results_sweep.py sweep` every 30 minutes around the clock, and
  `results_sweep.py recheck` daily at 10:00. `window_day` decides whether a
  sweep has work. So DST, the PC's own time zone and a weekend start all
  live in tested code, not in a trigger. Out of window costs one process
  start and no request.
- **A window belongs to its start day.** Saturday 00:30 is Friday night's
  weekday window. Monday 01:30 is Sunday's weekend window. The sweep asks
  only for that day's games, the games whose tip-off date is that day
  (brief 38: match on tip-off date, never end time).
- **Wall-time comparison after an aware conversion.** The instant is
  converted to ET with `zoneinfo`, then compared on wall times. That gives
  the spring night (02:00 never happens) 22 sweeps and the fall night
  (01:00–02:00 twice) 25 sweeps. A plain wall-clock implementation can't
  tell the two 01:30s apart; an instant comparison against `02:00` built
  with fold 0 counts 03:00 EDT as in. The tests pin both.
- **"Due" is elapsed time.** `due_at` adds 3 hours in UTC. Python's
  `aware_dt + timedelta` with a `ZoneInfo` tzinfo is wall-clock
  arithmetic: on 2027-11-06 it would make a 23:30 tip-off due an hour late
  (07:30Z instead of 06:30Z). The test pins it.
- **Ask only when something is due.** Tip-off times come from the schedule
  copy, not the API. One request per sweep that has work: `dates[]=<D>`
  returns every game of the day. A typical night is a handful of requests,
  far under 4 a minute.
- **Attempts count per (game, date).** "Tried" means the game was due and
  pending when the sweep asked for its day. A postponed game's state is
  keyed to the date it was postponed from, so when the next schedule file
  moves it, the new date starts clean. If the id changes too, it is a new
  key anyway.
- **The raw store says what is written.** State holds only attempts and
  stops. "Written" is "the raw store has a record for that nba id", so the
  two cannot disagree.
- **The sweep log is the evidence.** EVENTS-022's compare reads
  `sweeps.jsonl` to measure "written within two sweeps of turning Final"
  (the last sweep that saw the game not Final, to the sweep that wrote it).
  So every in-window run logs a line, `requested` false included, with each
  returned game's `status_state`.
- **`current_season` moves to `dataset.py`.** The scraper needs it, and
  importing `refresh_handler` would pull in kagglehub, boto3 and,
  through `nba_history`, the models. A move, not a copy (DRY). The refresh
  re-imports it, so its tests and `__all__` don't change. It uses
  America/Toronto. The scraper passes an ET date, which gives the same season
  (both zones share the October boundary).

## The data directory (outside the repo)

`RESULTS_DATA_DIR`, set to `C:\data\nba-results` by the runbook:

- `raw\<season>\<bdl id>.json`: the raw store (EVENTS-019)
- `out\<season>\`: the five built files
- `schedule\LeagueSchedule<YY>_<YY>.csv`: the schedule copy. Until
  EVENTS-021 downloads it each run, the human puts it there by hand
  (`aws s3 cp` from `nba-eoin/`)
- `state\<season>.json`, `sweeps.jsonl`, `run.lock`

## Exit codes (Task Scheduler's "Last Run Result")

0 done or nothing to do; 1 a game problem reported (unmatched, layout drift,
raw conflict, still not Final a day later); 2 configuration; 3 source
failed. EVENTS-021 adds 4 (AWS sign-in expired or refused) and 5 (upload
rejected by the bucket guard).

## Traps

- **`tzdata` on Windows** (EVENTS-018's brief): without it the first
  `ZoneInfo("America/New_York")` raises on the PC. CI cannot catch it.
- Inject the clock (`now=`); don't freeze it with freezegun. The window
  functions take an aware instant, and the DST tests are a table of UTC
  instants.
- `Register-ScheduledTask` with `-StartWhenAvailable` runs a missed sweep
  late after the PC wakes. A sweep and the recheck can then start together,
  which is why the lock exists. A killed run leaves the lock behind, which is
  why it goes stale after 15 minutes.
- The free tier counts 429s. The limiter (EVENTS-019) is per process; two
  processes would each allow 4, which is another reason for the lock.
- `test_refresh_handler.py` is forbidden on purpose: the move must keep it
  passing untouched.
- Roles: tests `test_agent`; `app/results/`, `dataset.py`,
  `refresh_handler.py` and the script `code_agent`; the docs
  `context_maintainer`.

## Director follow-ups

The PC runbook (Task Scheduler lines, the data directory, the environment
variables) is a Standards part, written by the Director after EVENTS-022
(see EVENTS-022's brief).

# EVENTS-022: results scraper, shadow mode and the go-live switch

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Brief 38 deliverable 6, ADR 0047 decision 7: the scraper is proven before it
loads. Over 14 game days and at least 100 games in shadow, there must be
zero mismatches with Kaggle on game id, teams and final score, and every game
must be written within two sweeps of turning Final. A failure restarts the
count. This unit is the measuring tool and the switch. Track 43's launch
unit (`INFRA-012`) waits on its go-live (ADR 0046).

## Design (settled here)

- **The switch is an argument, not a code edit.** Shadow is the default:
  after EVENTS-021, sweeps already upload and never invoke. `--invoke-load`
  on the scheduled tasks' arguments turns loading on, and removing it turns
  it off. Brief 38 said "a flag or argument the human flips". An argument in
  the task is visible in Task Scheduler, survives reinstalls of the venv,
  and needs no file the code must find.
- **Invoke only on change, but never lose one.** The load is async
  (`InvocationType` Event, no retry, `EventInvokeConfig` 0). The PC never
  learns whether it ran: a load locked out by a running Kaggle load fails
  silently. So the sweep invokes after any upload and again whenever the
  last invoked digest differs from the last uploaded one, and the 10:00
  recheck invokes too when something changed. Loads are idempotent
  (EVENTS-021's insert-only rule). Timing: the refresh's load starts at 09:00
  UTC (04:00/05:00 ET); sweeps end at 02:00 ET and the recheck is at 10:00 ET,
  so they don't normally overlap.
- **Compare against the public schedule route**, not the database:
  `GET /events/seasons/{season}/schedule` is public, serves `final` games
  with their nba id and score (`backend/app/events/routes.py:256`), and is
  what a user sees. Teams are compared by abbreviation because `TeamRefOut`
  carries the internal id, not nba.com's. One request per run. The API base
  is an argument (the site's `/api` behind CloudFront); no domain is
  hard-coded.
- **"Within two sweeps"** is measured from `sweeps.jsonl` (EVENTS-020): from
  the last sweep that saw the game not Final, to the sweep that wrote it. A
  game the sweeps never saw unfinished is counted from when it became due.
  A Kaggle game on a swept date that the scraper never wrote is "missing",
  a failure. An unmatched game that never got written shows up this way.
- **Restart.** Measures count only games written after the latest failure.
  The printout names the restart time, so the human sees why the count is
  low.
- **After go-live the compare is circular.** The app's games then come
  partly from the scraper itself. From then on the loader's conflict check
  (`SportsDataConflictsAlarm`, EVENTS-008) compares every Kaggle game with the
  scraper's, since the first writer's score stands and a disagreement alarms.

## The go-live, for the PR body (the human, after "proven: yes")

1. `[Environment]::SetEnvironmentVariable("LOAD_FUNCTION_NAME", "<SportsDataLoadFunctionArn>", "User")`
2. `Set-ScheduledTask -TaskName "FanwireResultsSweep" -Action (New-ScheduledTaskAction -Execute "<repo>\backend\.venv\Scripts\python.exe" -Argument "scripts\results_sweep.py sweep --invoke-load" -WorkingDirectory "<repo>\backend")`
3. The same for `FanwireResultsRecheck` with `recheck --invoke-load`.
4. Rollback: steps 2 and 3 without `--invoke-load`.

The task names come from the PC runbook (Director follow-up below), which
registers both tasks with `New-ScheduledTaskSettingsSet -StartWhenAvailable`.

## Traps

- A fake schedule response that drifts from the real one makes the compare
  pass against nothing. The test validates the fake against
  `app.events.schemas.ScheduleOut`. Tests may import it; `app/results` may
  not (the boundary test).
- `date` in the schedule route is naive US Eastern. Compare dates by
  `.date()`, never via UTC.
- The proof window is game days, not calendar days: an All-Star break adds
  calendar time.
- `tzdata` on Windows (EVENTS-018's brief).
- Roles: tests `test_agent`, code `code_agent`, docs `context_maintainer`.

## Director follow-ups

- **The PC runbook**: a new part under `wiki/CodeContext/Standards/` (for
  example `build-deployment-results-scraper.md`, linked from
  `build-deployment.md`). It covers the checkout and venv (`pip install -e
  ".[dev]"` after the `tzdata` PR), the user environment variables
  (`RESULTS_DATA_DIR=C:\data\nba-results`, `BALLDONTLIE_API_KEY`,
  `SPORTS_DATA_BUCKET`, `AWS_PROFILE=fanwire-results-scraper`,
  `AWS_DEFAULT_REGION=ca-central-1`, later `LOAD_FUNCTION_NAME`),
  `aws configure sso`, the two `Register-ScheduledTask` lines (sweep every
  30 minutes, recheck daily at 10:00, both `-StartWhenAvailable`), the
  exit codes, the probe, the compare, the go-live and the rollback. Units
  can't write `Standards/`.
- `wiki/GeneralContext/`: `06-nba-data.md` (two writers for the current
  season), `index.md` (the `events/` row, the out-of-scope "one sports-data
  source" line, Task prompts), `29-outstanding-work.md` (this track's row),
  `38-results-scraper*.md` deleted when done, and one `Timeline/` line.

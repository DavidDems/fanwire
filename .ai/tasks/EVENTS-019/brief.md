# EVENTS-019: results scraper, the balldontlie client and the CSV writer

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Brief 38 deliverable 3 (ADR 0047). The scraper reads final scores from
balldontlie's free tier and writes them in the Kaggle files' shape, so the
existing loader (`load_nba_history`, `backend/app/events/nba_history.py:439`)
stores them unchanged. This unit is the source and the files. It sends no
upload and makes no load call (EVENTS-021, EVENTS-022), and nothing runs on a
schedule yet (EVENTS-020).

## Verified facts (the Director, 2026-11-27; brief 38's API part)

- Free tier: 5 requests/min, includes Games. Over the limit: 429. An endpoint
  outside the tier: 401. The limiter allows at most 4 a minute.
- The docs' examples use `/v1/games`; the OpenAPI spec and the home page use
  `/nba/v1/games`. Default `/nba/v1/games`; `BALLDONTLIE_GAMES_PATH`
  overrides it, so whichever answers is configuration, not a code change, and
  no test changes.
- The docs show `postponed` and `home_q1`..`home_ot3` (and the visitor's)
  "for 2023 season and beyond"; the OpenAPI spec lacks them. Both shapes
  parse; the writer handles either.
- `status` is free text ("7:00 pm ET", "Final"). Read `status_state`, never
  `status`. `period` can read 4 for an overtime final.
- Docs examples give `datetime` in UTC with `Z` (`2025-01-05T23:00:00.000Z`).
  Accept `Z` or an explicit offset; refuse a naive value (a guessed zone is
  a wrong date at midnight).
- Terms: the key is never shared; the data is "best effort" and must be
  verified before it settles anything (the shadow proof and the loader's
  conflict alarm are that check).

## Design (settled here)

- **Files:** `source.py` (`ResultsSource`, `ApiGame`, `parse_game`,
  `LayoutDrift`, `STATUS_STATES`), `balldontlie.py` (`BalldontlieSource`,
  `RateLimiter`, `SourceConfigError`, `SourceRefused`, `SourceUnavailable`),
  `store.py` (`RawStore`, `RawConflict`), `csv_writer.py` (headers,
  `write_season`), and `scripts/results_probe.py`. `BalldontlieSource` is the
  Adapter `gof-patterns.md` reserves for "a future second data vendor": the
  vendor's JSON stays behind `ResultsSource`.
- **The opener is injected** (`opener=urllib.request.urlopen`), as
  `refresh_handler.handler` injects `source` and `lambda_client`
  (`backend/app/events/refresh_handler.py`, `handler`). Tests pass a fake opener and
  a fake clock and sleep; no `responses`-style library (no new dependency).
- **The raw store is the source of truth.** Each Final game's raw JSON
  object, its nba.com id and its matched schedule row are kept on disk. The
  CSVs are a pure function of the store, so rebuilding is byte-equal and a
  later schedule change (a postponed game's new id) cannot change a written
  game. **First writer stands:** a different record for a stored id is a
  `RawConflict`, reported, never overwritten. That mirrors the loader's
  `GameConflict` rule and keeps every rebuilt file growing, which the bucket
  guard requires (a smaller file is rejected; brief 38 "Mechanics").
- **Where it lives on the PC:** under `RESULTS_DATA_DIR`, outside the repo.
  The runbook sets `C:\data\nba-results` (next to the human's `C:\data\nba`):
  `raw\<season>\`, `out\<season>\` (the built files), and from EVENTS-020
  `state\`, `sweeps.jsonl` and `schedule\`. This unit's code takes paths as
  arguments; EVENTS-020's CLI reads the variable.
- **What the files carry.** The fixture headers are the contract. Phase 1
  knows teams, score, date and the schedule's copy fields. Blank otherwise:
  the loader reads only `REQUIRED_COLUMNS` (`nba_history.py:183`).
  `TeamStatistics.csv`'s `numMinutes` blank is read as `None`
  (`nba_history.py:619`), which is harmless with no box rows.
  `PlayerStatistics.csv` and `Players.csv` are header-only because the loader
  needs all four files (`nba_history.py:459`).
- **Line scores only when they add up.** The loader's `_line_score`
  (`nba_history.py:623`) needs q1–q4 and takes ot1, ot2 and otAll. balldontlie
  stops at ot3, so a 4OT game fails the sum and is written blank. A blank line
  score means "none stored", and Kaggle's later load sets it.

## The loader round trip (why the tests are shaped this way)

`_write_games` (`nba_history.py:889`): a new game is inserted with an empty
box score; on a second identical run it is "already present"; a later run
with box rows and different non-key fields (line scores, arena, date) is
"updated" and gets its box score (`needing_box`). The conflict check
(`_conflict`, `:960`) compares only teams and score. So Kaggle after the
scraper works today. The opposite order (scraper after Kaggle) would blank
Kaggle's line scores. EVENTS-021 closes that with the scraper load's
insert-only rule. Don't fix it here.

## The first call

The human runs `python scripts/results_probe.py --date <a finished date> --teams`
from `backend/` with `BALLDONTLIE_API_KEY` set as a user environment variable
(one PowerShell line, typed by the human:
`[Environment]::SetEnvironmentVariable("BALLDONTLIE_API_KEY", "<key>", "User")`).
That is two requests, within the limit. If the path 404s, the human reruns it
with `$env:BALLDONTLIE_GAMES_PATH = "/v1/games"`. The unit records the
answers in `0x02e`. **The session never handles the key.**

## Traps

- `urllib.parse.urlencode([("dates[]", d) ...])` encodes the brackets
  (`dates%5B%5D`). Servers accept both forms; tests should assert the decoded
  query, not the raw string.
- `urllib.error.HTTPError` is also a file-like response. Read its headers
  for `Retry-After`, and close it.
- `json.loads` of a 200 body that is HTML (a CDN error page) is
  `SourceUnavailable`, not a crash.
- Redacting: build every message without the key in the first place, and
  break the cause chain (`from None`), the way
  `refresh_handler.handler` does with `redact_token`
  (`backend/app/events/kaggle_source.py:45`).
- `tzdata` on Windows: see EVENTS-018's brief. The writer's America/New_York
  conversion fails on the PC without it.
- Testcontainers' Reaper does not start on this machine; the Postgres tests'
  proof is CI's backend-test.

## Director follow-ups

`wiki/GeneralContext/Prompts/38-results-scraper-api.md` records the first
call's answers. `wiki/CodeContext/Standards/gof-patterns.md` "Adapter" names
`BalldontlieSource` behind `ResultsSource`.

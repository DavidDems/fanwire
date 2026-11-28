---
type: prompt
---

# 38 (part) — Results scraper: the order the units run in

**Part of [`38-results-scraper.md`](38-results-scraper.md).** The six unit
specs are in `.ai/tasks/`. Each spec's first criterion is its start gate.
Each unit is one hand-run loop (`Architecture/director-sessions.md` "The
loop, per unit"): its own worktree and `agent/<ID>` branch, then a PR the
human merges.

## Order

| Step | Unit | What it builds | Runs |
|---|---|---|---|
| 1 | `EVENTS-018` | `app/results/ids.py`: balldontlie → nba.com game and team ids | first |
| 1 | `INFRA-010` | `s3:GetObject` on `nba-scraper/*` for `SportsDataLoad` | in parallel with steps 1–3 |
| 2 | `EVENTS-019` | `ResultsSource`, the balldontlie client, the CSV writer, `results_probe.py` | after `EVENTS-018` merges |
| 3 | `EVENTS-020` | the ET window, "due" and retries; `results_sweep.py sweep\|recheck` | after `EVENTS-019` merges |
| 4 | `EVENTS-021` | the shared upload check, upload to `nba-scraper/`, the `"source"` allowlist | after `EVENTS-020` merges |
| 5 | `EVENTS-022` | shadow mode, `results_compare.py`, the `--invoke-load` switch | after `EVENTS-021` and `INFRA-010` merge |

- **Steps 1 to 4 are a chain.** Each unit imports the one before it and
  edits the same files (`app/results/`, `refresh_handler.py`), so only
  `INFRA-010` runs alongside them. It shares no file with any of them, and
  the grant is harmless on its own.
- **`INFRA-010` deploys before step 5.** The human approves `deploy.yml`,
  then does its PR body's manual steps: the `FanwireResultsScraper`
  permission set and `aws configure sso`.
- **`EVENTS-019` stops for one manual call.** The human sets
  `BALLDONTLIE_API_KEY` as a user environment variable (the session never
  sees the value), then runs the probe once. Its answers (the path, quarter
  scores, `datetime`'s time zone) go in
  [`38-results-scraper-api.md`](38-results-scraper-api.md) before the client
  is finished.
- **`EVENTS-021` shares `load_handler.py` with `EVENTS-024`** (track `40`).
  Whichever starts second is cut from a main that holds the other.

## After the units merge

1. **Shadow.** The human registers the two scheduled tasks without
   `--invoke-load` (the PC runbook). The sweeps upload and never load.
   `results_compare.py` prints the "proven" measures: 14 game days and at
   least 100 games, zero mismatches, every game within two sweeps of Final.
2. **Go-live**, only after the human confirms "proven: yes": `EVENTS-022`'s
   PR body steps add `--invoke-load`. Track `43`'s `INFRA-012` waits on this.
3. **Docs** (Director PR): brief 38's deliverable 7 and each unit brief's
   "Director follow-ups", the PC runbook part first. Then retire brief 38 and
   its parts.

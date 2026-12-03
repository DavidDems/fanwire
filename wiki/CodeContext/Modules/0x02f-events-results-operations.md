---
type: reference
---

# 0x02f — Events: running the results scraper

**Agent-facing.** Part of [[0x02-events]]. How the results scraper ([[0x02e-events-results]]) runs on the human's PC, and what goes wrong there. Current-state only.

## Live

**The scraper has loaded since 2026-12-02.** Both scheduled tasks pass `--invoke-load`, so every upload to `nba-scraper/` is followed by a `"source": "scraper"` `SportsDataLoad`. The human chose to go live before the 14-game-day proof that [[wiki/GeneralContext/Decisions/0047-results-scraper-second-source|ADR 0047]] set, so the proof was never completed. The loader's insert-only conflict check (`SportsDataConflictsAlarm`) is the comparison with Kaggle from then on. The daily Kaggle refresh keeps running unchanged ([[0x02b-events-loading]]).

## The PC

- **Tasks:** `FanwireResultsSweep` every 30 minutes and `FanwireResultsRecheck` daily at 10:00. Both are registered with `-StartWhenAvailable` and `WakeToRun` false. Task Scheduler's history is disabled, so a task's last result is the only record there.
- **Where it runs:** from the runner worktree `fanwire-scraper-run`, with `RESULTS_DATA_DIR` at `C:\data\nba-results` and `LOAD_FUNCTION_NAME` set. The run log is `sweeps.jsonl` (one line per in-window run, carrying `invoked`) and the upload state is `uploaded.json`.
- **Access:** the AWS profile `fanwire-results-scraper`, an IAM Identity Center permission set `FanwireResultsScraper` in the workload account. It allows `s3:GetObject` and `s3:PutObject` on `nba-scraper/*`; `s3:GetObject` on `nba-eoin/LeagueSchedule*`; `s3:ListBucket` limited to the `nba-scraper/*` prefix; `kms:GenerateDataKey` and `kms:Decrypt` on the bucket's CMK; and `lambda:InvokeFunction` on `SportsDataLoad` only. No long-lived keys.

## What goes wrong

- **The SSO session expires.** The token refreshes only while the Identity Center session lasts (8 hours by default). After that, an in-window run keeps its files, fails the upload or invoke with exit 4, and logs `invoked: false`. The first run after `aws sso login --profile fanwire-results-scraper` uploads and invokes.
- **The laptop sleeps.** In Modern Standby (power source change, network off by policy) scheduled runs don't fire, since `WakeToRun` is false. A night's games then arrive with the next 10:00 recheck, or by hand with `results_sweep.py recheck --date YYYY-MM-DD --invoke-load`. This happened on 2026-12-01: the 22:00 ET sweep's upload failed on an expired session, the laptop slept from 22:18 to 09:44, and a manual recheck pushed the games the next evening.
- **Diagnosing missing scores:** read `sweeps.jsonl` and `uploaded.json`, check the session with `aws sts get-caller-identity --profile fanwire-results-scraper`, and look for Kernel-Power events 506/507 (standby entry and exit) before suspecting code. A sweep outside its ET window makes no AWS call and writes no log line.
- **Before October 2027:** `nba-scraper/` keeps fixed file names, so the new season's first `Games.csv`, smaller than the finished season's, fails the upload guard (`check_upload`, exit 5). It needs a change before the 2027-28 season's first sweep.

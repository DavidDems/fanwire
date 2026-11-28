# EVENTS-021: results scraper, the shared check, the upload and the load's source key

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Brief 38 deliverable 5 (ADR 0047 decision 6: two writers, kept apart). The
scraper must never replace a good copy in the unversioned bucket with a bad
one, which is exactly the refresh's guard. So the guard becomes public and
shared. The load learns to read the scraper's prefix, behind an allowlist,
and nothing about the default event changes. After this unit the sweeps
upload, which is shadow mode, but never invoke the load. The switch is
EVENTS-022's.

## Design (settled here)

- **`app/events/upload_check.py`, not `refresh_handler`.** Importing
  `refresh_handler` from the PC drags in kagglehub and, through
  `nba_history` (`backend/app/events/refresh_handler.py:56`), the models. The
  new module takes the required columns as an argument, so it imports neither
  `nba_history` nor `schedule`. The refresh passes
  `REQUIRED_COLUMNS.get(name, SCHEDULE_COLUMNS)`, today's line
  (`refresh_handler.py:175`), and keeps raising `DatasetRefreshRejected` with
  the same message, so its tests stay byte-for-byte untouched.
- **Absence by listing (a latent defect, fixed here).** `_existing`
  (`refresh_handler.py:133`) calls `head_object` and treats a 404 as "no
  object". S3 answers 404 for a missing key only when the caller may list the
  bucket. The refresh's `s3:ListBucket` (and the PC's) carries an `s3:prefix`
  condition, and a HeadObject request has no prefix in its context, so it is
  likely refused as 403. moto doesn't model this, so the refresh's
  first-ever-upload test is green while production would fail. Every
  `nba-eoin/` object already existed when the refresh went live, so it has
  never been exercised. For `nba-scraper/`, the first upload is always that
  case. `list_objects_v2(Prefix=key, MaxKeys=1)` satisfies both conditions
  (`nba-eoin/Games.csv` matches `nba-eoin/*`). The decisions and messages
  don't change.
- **The load's `source` key.** `_SOURCES = {"scraper": "nba-scraper/"}`. It
  is validated in `_seasons` (`backend/app/events/load_handler.py:111`)
  before `_config`, so a bad source never reaches S3 or the database.
  `_download` (`:176`) takes the prefix. The S3 layout for
  `source=scraper` is the same five names as `nba-eoin/`:
  `nba-scraper/Games.csv`, `PlayerStatistics.csv`, `TeamStatistics.csv`,
  `Players.csv`, `LeagueSchedule<YY>_<YY>.csv`.
- **Insert-only for the scraper (a gap the brief didn't name).**
  `_write_games` (`backend/app/events/nba_history.py:889`) updates every
  non-key field of a stored game that differs: date, venue, labels and line
  scores. The scraper writes blank line scores without quarter fields, and
  its date and arena may differ from Kaggle's. So a scraper load after
  Kaggle's would blank Kaggle's line scores, and the next 09:00 refresh would
  restore them, every day. Ownership (ADR 0047 decision 4) says Kaggle owns
  everything but the final score, so a scraper load only inserts new games.
  The conflict check (`_conflict`, `:960`) still runs both ways: that is the
  go-live check `SportsDataConflictsAlarm` relies on. The schedule is still
  replaced from the scraper's copy, which is the nba-eoin copy fetched minutes
  earlier.
- **Uploads skip unchanged files** by sha256 in `uploaded.json`. A failed run
  (expired sign-in) leaves the record unchanged, so the next run uploads.
  The files only grow (EVENTS-019's first-writer rule), so the size guard
  never fires in phase 1.

## PC configuration (user environment variables, set once)

`RESULTS_DATA_DIR=C:\data\nba-results`, `BALLDONTLIE_API_KEY` (the human
types it), `SPORTS_DATA_BUCKET=<Fanwire-Storage output SportsDataBucketName>`,
`AWS_PROFILE=fanwire-results-scraper`, `AWS_DEFAULT_REGION=ca-central-1`.
The profile comes from `aws configure sso` against the permission set
`FanwireResultsScraper`. Its exact policy is in INFRA-010's brief.

## Traps

- **Only the load waits for INFRA-010's deploy.** The upload needs just the
  permission set. The load with
  `source=scraper` gets AccessDenied on `nba-scraper/` until INFRA-010
  deploys, and nothing invokes it before EVENTS-022.
- **EVENTS-024** (predictions, `SportsDataLoaded`) also edits
  `load_handler.py`. Whichever runs second starts from a main holding the
  other.
- `tzdata` on Windows (EVENTS-018's brief).
- botocore's SSO exception classes: verify the four names against the
  installed botocore before the tests import them.
- An SSO-expired botocore raises at the first call, not at `boto3.client()`.
  Catch around the calls.
- Roles: tests `test_agent` (refresh's test file forbidden: it must not
  change); code `code_agent`; the three docs `context_maintainer`.

## Director follow-ups

`wiki/CodeContext/Standards/build-deployment-post-deploy.md` "Load sports
data": the optional `source` key. The EVENTS-008 latent 403 (above) is worth a
line in the PR body: the fix covers the refresh too.

---
type: reference
---

# 0x02e — Events: the results scraper

**Agent-facing.** Part of [[0x02-events]] (index, the attachment interface and resolved decisions).

## The package (`EVENTS-018`)

`backend/app/results/` is the results scraper ([[wiki/GeneralContext/Decisions/0047-results-scraper-second-source|ADR 0047]]). It puts a game's final score on the schedule tab the night it is played, using balldontlie's free tier. It runs on the human's PC, not in the deployed app, and never touches the database. **Connection rule:** from `app.events` it imports only `app.events.dataset`, never `app.events.models`, `app.db`, SQLAlchemy or another module's service. It does not import `app.events.schedule` either, because that file imports the models. `tests/results/test_ids.py` parses every `app/results/*.py` with `ast` to pin this. The package holds the ids (`EVENTS-018`), the source, the raw store and the writer (`EVENTS-019`), and the sweep (`EVENTS-020`). The upload (`EVENTS-021`) and the load switch (`EVENTS-022`) follow.

## Ids: balldontlie to nba.com (`ids.py`)

balldontlie has its own game and team ids, and no nba.com id. Every stored row is keyed by nba.com ids, so `ids.py` is the bridge. It is pure: no network, no AWS, no file written.

- **Teams.** `TEAM_TABLE` is a fixed tuple of 30 frozen `BdlTeam(bdl_id, abbreviation, nba_team_id)`. The ids are balldontlie's 1–30, taken from its documented team listing; `EVENTS-019`'s first real call confirms them. Tests pin the table to `dataset.TEAMS`: the same 30 nba.com ids, each abbreviation equal to `TEAMS`', and the bdl ids and abbreviations each distinct. `nba_team_id(bdl_id, abbreviation)` looks up by id and checks the abbreviation the API sent. Either an unknown id or a mismatched abbreviation raises `UnknownTeam`, so a renumbered or reused id fails instead of mapping a game to the wrong team.
- **The schedule.** `read_schedule(path, season)` reads a `LeagueSchedule<YY>_<YY>.csv` with `dataset.read_rows(path, SCHEDULE_READ_COLUMNS)` and applies `schedule.py`'s reading rules:
  - a row of another season is a `DatasetError`;
  - preseason (`1`) and All-Star (`3`) rows are dropped, and an unknown prefix is a `DatasetError`;
  - identical duplicate rows collapse to one, and duplicates that disagree are a `DatasetError`;
  - a `0` or blank team is undecided (`None`), and a `00:00:00` start is `time_tbd`.

  Each `ScheduleRow` keeps `tip_off` as the file's naive US Eastern time. Its copy fields (team city and name, arena, label, sub-label, series game number) stay as the file's exact text, so `EVENTS-019`'s writer can copy them byte for byte. Unlike the load, it does not check decided team ids against `TEAMS`: such a row simply never matches. The load still rejects that file.
- **Matching rule.** A game matches on its **ET tip-off date + home + away**. `tip_off_date` converts the API's aware `datetime` to `America/New_York` with `zoneinfo`, never with a fixed offset, and the API's `date` field is never used. A 22:30 tip-off whose UTC date is the next day still belongs to the earlier day. `match_game(index, when, home, away)` is the sweep's one entry point: it maps the teams, then the date, then calls `ScheduleIndex.match`. `ScheduleIndex.on_date` lists a date's rows by tip-off then id, rows with undecided teams included, because the sweep needs their tip-off. A row with an undecided team never matches. The matcher has no memory: a postponed game matches on its new date in whichever schedule file it is given.
- **Unmatched games write nothing.** There are three cases, all subclasses of `UnmatchedGame`:
  - `UnknownTeam`;
  - `NoScheduleRow` (which also covers home and away reversed);
  - `AmbiguousScheduleRows` (the candidate gameIds in ascending order).

  Each message names the date or team concerned. The caller reports the game and writes no row for it.
- **Windows.** `zoneinfo` needs the `tzdata` package on the PC (`backend/pyproject.toml`, Windows marker). CI's Linux containers have a system time-zone database, so CI cannot catch its absence.

## The source (`source.py`, `balldontlie.py`, `EVENTS-019`)

- **The protocol.** `ResultsSource` is a `typing.Protocol` with one method, `games(dates)`: every raw game object the source has for those ET dates, all pages. The sweep depends on it, never on the vendor. `BalldontlieSource` is the Adapter behind it ([[wiki/CodeContext/Standards/gof-patterns|GoF patterns]]).
- **The strict parse.** `parse_game(raw)` returns a frozen `ApiGame`:
  - **Required:** `id`, `datetime` (with `Z` or an explicit offset), `status_state` (one of `STATUS_STATES`), both teams' `id` and `abbreviation`, both scores, `season` and `postseason`.
  - **Optional:** `postponed`, and `home_q1`…`home_q4`, `home_ot1`…`home_ot3` and the visitor's, each an int or null.

  A missing or mistyped field, a naive `datetime` or an unknown state raises `LayoutDrift`, naming the game and the field. A bool is never accepted as an int. `status` (free text) is never read. `is_final` is `status_state == "final"`. `stops_retries` is true for `postponed`, `canceled`, or `postponed: true`. Overtime is never inferred from `period`.
- **The client.** It sends `GET <base_url><games_path>?dates[]=…&per_page=100`, adds `cursor=<meta.next_cursor>` after the first page, and stops when that is absent or null. Requests carry the key as the bare `Authorization` header and a fixed `User-Agent`, with a 30 s timeout. `from_environment()` reads three variables:
  - `BALLDONTLIE_API_KEY` (required; unset or blank is `SourceConfigError`, naming the variable);
  - `BALLDONTLIE_BASE_URL` (optional; default `https://api.balldontlie.io`);
  - `BALLDONTLIE_GAMES_PATH` (optional; default `/nba/v1/games`).

  Every request, retries included, passes one `RateLimiter`: at most 4 in any 60 s, under the free tier's 5.
- **Retries.** A 429 waits `Retry-After` when it is a whole number, else 60 s, and retries at most 3 times before `SourceUnavailable`. A 401 or 403 is `SourceRefused` at once (the key was refused, or the endpoint is outside the tier). Every other failure is `SourceUnavailable` at once, and the next sweep is the retry. That covers other HTTP statuses, network errors, timeouts, and a body that is not JSON with a `data` list.
- **The key is never emitted.** It is only ever in the request header: never in a message, a log, a file or the source's `repr`. An exception whose text could quote it is re-raised `from None`, with the key replaced by `[redacted]`.

## The raw store (`store.py`)

`RawStore(root)` keeps one file per Final game at `<root>/raw/<season>/<balldontlie game id>.json`. Each file holds `nba_game_id`, the matched `schedule_row` and the raw `game` object. It is serialised with sorted keys, compact separators and ASCII, plus a newline, and written through a temporary file and `os.replace`. The store is the source of truth: the CSVs are rebuilt from it.

**The first writer stands.** `put` returns True when it wrote and False when an identical record exists. A different record for a stored id is a `RawConflict`, and the stored file stays as it is. So the store, and every file rebuilt from it, only grows. `put` refuses a game that is not Final.

On the PC the root is under `RESULTS_DATA_DIR` (`C:\data\nba-results`), outside the repo.

## The writer (`csv_writer.py`)

`write_season(store, season, schedule_path, out_dir)` writes five files, the loader's input ([[0x02b-events-loading]]):
- `Games.csv`, `TeamStatistics.csv`, `PlayerStatistics.csv` and `Players.csv`;
- a byte-for-byte copy of the schedule file. `schedule_copy_name` builds its name; it is the twin of `schedule.schedule_file_name`, which the connection rule keeps out of reach.

The headers are the fixture files' own, column for column. The format:
- UTF-8 without BOM, LF line endings, minimal quoting, integers without a decimal point;
- `gameDateTimeEst` is the API `datetime` in America/New_York;
- `Games.csv` rows are sorted by `gameId`, with two team rows per game, home first;
- the player files hold the header line only.

**What gets filled.** Teams, scores, `winner`, `home` and `win` come from the API. The copy fields (city, name, arena, labels, series game number) are the stored schedule row's raw text. Every other column is blank, `numMinutes` included.

**Line scores.** `q1Points`…`q4Points`, `ot1Points`, `ot2Points` and `otAllPoints` (ot1+ot2+ot3, blank with no overtime) are written for both teams only when all eight quarters are ints and each team's periods add up to its score. Otherwise every period column of both rows is blank. A 4OT game fails the sum, because balldontlie stops at ot3. A blank line score means none is stored, and Kaggle's later load sets it.

**Byte-equal.** Two runs over one store give identical bytes, whatever order the store's files were written in.

**The loader round trip** (`tests/results/test_results_load.py`). The written files load with the game, its score and an empty box score. A second load changes nothing. A later Kaggle load of the same game adds its box score and line scores, with no conflict.

## The sweep (`window.py`, `sweep.py`, `scripts/results_sweep.py`, `EVENTS-020`)

**The scheduler is dumb; the code decides.** The PC's Task Scheduler runs `results_sweep.py sweep` every 30 minutes around the clock and `results_sweep.py recheck` daily at 10:00. Outside a window a sweep returns at once: no source call, no file, no log line.

**Window** (`window_day(now)`, an aware instant; a naive one is `ValueError`). The instant is converted to `America/New_York` with `zoneinfo`, then compared on wall times. A window belongs to its start day D: from 21:30 (D Monday to Friday) or 15:00 (D Saturday or Sunday) to 02:00 on D+1, both ends included. Saturday 00:30 is Friday's window; Monday 01:30 is Sunday's. Counting every :00 and :30 UTC instant, the spring-forward night of 2027-03-13 holds 22 sweeps (02:00 never happens), the fall-back night of 2027-11-06 holds 25 (01:00–02:00 happens twice) and an ordinary Saturday, 2027-11-13, 23.

**Due** (`due_at(row)`). Tip-off localized to ET, converted to UTC, plus 3 hours of elapsed time. Adding the hours to an aware ET datetime would be wall-clock arithmetic, an hour late on the fall-back night. A `time_tbd` row is due at its date's window start. A 23:30 tip-off on 2027-03-13 is due at 07:30Z, after that night's window, so only the 10:00 recheck tries it.

**A sweep** reads `schedule/<schedule copy>` for day D and season `current_season(D)` and finds D's pending games: due, not in the raw store, not stopped, fewer than 8 attempts. Only if there is one does it call `source.games([D])`, once. Each returned game is parsed (`LayoutDrift` is that game's problem), matched and, when Final, put in the raw store (`UnmatchedGame`, `RawConflict` are problems; nothing is written). A postponed or canceled game stops its (game, date) without counting an attempt; every pending game still unwritten after the call gains one. When anything was written, `write_season` rebuilds `out/<season>/`. "Written" is "the raw store has it": the state holds only attempts and stops.

**The recheck** (`recheck [--date]`) targets the day before `now`'s ET date by default, asks once if any game of that day is unwritten and not stopped, ignores the cap and counts no attempt. A game still not Final after it is reported "still not Final a day later".

**State** `state/<season>.json`, canonical JSON keyed `"<nba_game_id>@<YYYY-MM-DD>"` with `attempts`, `stopped` (`null`, `"postponed"`, `"canceled"`) and `last_status_state`. Keyed by date on purpose: a postponed game that reappears in a later schedule file on a new date starts clean.

**Log** `sweeps.jsonl`: one line per in-window run or recheck, `{"at", "mode", "day", "season", "requested", "due", "games": [{"bdl_game_id", "nba_game_id", "status_state", "written", "problem"}]}`. A run whose source call failed still logs its line (`requested` true, no games) and counts no attempt. `EVENTS-022`'s compare measures lateness from it.

**Lock** `run.lock`: a second run while it is younger than 15 minutes prints "another results run is in progress" and exits 0; an older one (a killed run) is replaced; it is removed when the run ends, also on error.

**Exit codes** (Task Scheduler's "Last Run Result"): 0 done or nothing to do; 1 a game problem (one stderr line each); 2 configuration (`RESULTS_DATA_DIR` unset or not a directory, no key, no schedule copy); 3 the source failed. Configuration and source failures are one stderr line, never a traceback. The key is never printed.

**The data directory** (`RESULTS_DATA_DIR`, `C:\data\nba-results` on the PC): `raw\<season>\<bdl id>.json`, `out\<season>\` (the five files), `schedule\LeagueSchedule<YY>_<YY>.csv`, `state\<season>.json`, `sweeps.jsonl`, `run.lock`.

## The upload (`upload.py`, `EVENTS-021`)

A sweep inside a window and every recheck use S3; a sweep outside every window makes no AWS call. The client comes from the default credential chain (`AWS_PROFILE=fanwire-results-scraper`, `AWS_DEFAULT_REGION`), and `SPORTS_DATA_BUCKET` is required (exit 2 when unset). No Lambda client is ever created before `EVENTS-022`'s switch.

- **Schedule refresh, first.** `download_schedule` fetches `nba-eoin/LeagueSchedule<YY>_<YY>.csv` to a temporary file beside the copy and replaces the copy only when the download completes. When it fails and a copy exists, one line says the existing copy is used; with no copy, the run is exit 2 "no schedule copy".
- **Upload, after the run**, whenever `out/<season>/` exists: `upload_season` checks (`app.events.upload_check.check_upload`, the refresh's own guard) and uploads `Games.csv`, `PlayerStatistics.csv`, `TeamStatistics.csv`, `Players.csv` and the schedule copy, in that order, to `nba-scraper/<name>`. A file whose sha256 equals the one in `uploaded.json` (`{"nba-scraper/<name>": sha256}`, written after each upload) is skipped, so a run that failed part-way leaves the rest to the next run. A rejection uploads nothing further.
- **Exit 4**, AWS sign-in failed or refused: `NoCredentialsError`, `SSOTokenLoadError`, `UnauthorizedSSOTokenError`, `TokenRetrievalError`, a `ClientError` `AccessDenied` or `ExpiredToken`, or boto3's `S3UploadFailedError`. One stderr line names `aws sso login --profile fanwire-results-scraper` and says the files are kept and upload on the next run. **Exit 5**: an upload rejected by the guard, with its message. The raw store and built files are untouched by either.
- `nba-scraper/` holds one season's five files at a time, the same names as `nba-eoin/`.

## Shadow, the compare and go-live (`compare.py`, `scripts/results_compare.py`, `EVENTS-022`)

**The switch is an argument.** Shadow is the default: sweeps upload and never invoke. `sweep --invoke-load` / `recheck --invoke-load` (both scheduled tasks pass it since 2026-12-02, [[0x02f-events-results-operations]]) requires `LOAD_FUNCTION_NAME` (exit 2 before the source is called). After an upload, or while `uploaded.json`'s last invoked digest differs from its uploaded one, the run invokes `SportsDataLoad` once, `InvocationType="Event"`, payload `{"seasons": [<season>], "source": "scraper"}`. A failed invoke is exit 4 and the next `--invoke-load` run invokes again. Without the switch no Lambda client exists. Every `sweeps.jsonl` line carries `invoked`.

**The compare** (`results_compare.py --api-base URL [--season]`) makes one GET of the public `/events/seasons/<season>/schedule` and compares each stored game with the app's `final` game of the same `nba_game_id`, on team abbreviations and scores. A game the app hasn't final is "awaiting Kaggle". An app final on a requested sweep date absent from the store is "missing". **Lateness** is the number of sweep lines after the last that saw the game not Final, through the line that wrote it (or from its first due line); 2 or less is on time. A mismatch, a missing or a late game is a failure, and the count restarts after the latest one. **Proven:** since the restart, at least 14 game days (distinct ET dates), 100 games, no failure. Exit 0, 1 with any failure, 3 when the API can't be read.

**After go-live the compare is circular**: the app's games come partly from the scraper. The loader's `SportsDataConflictsAlarm` (insert-only conflict check) is the check from then on.

## The API as observed

One probe (2026-11-25's games): `/nba/v1/games` with no `next_cursor` on a single page; every game carries `home_q1`…`home_ot3` and the visitor's (overtime `null` without overtime, not yet seen in an overtime game; the sum check covers it) and a bool `postponed`; `datetime` is UTC with `Z`; `season` is the start year; franchises are ids 1–30, matching `ids.TEAM_TABLE`, and id 42 reuses `WAS`, which `nba_team_id` rejects.

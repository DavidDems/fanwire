# EVENTS-018: results scraper, the id mapping

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Track 38 (the results scraper, ADR 0047) puts a game's final score on the
schedule tab the night it is played, from balldontlie's free tier, run on the
human's PC. balldontlie has its own game and team ids and no nba.com id, while
every stored row is keyed by nba.com ids. This unit is the bridge, and the
first file of the new package. Nothing calls it yet: EVENTS-019 (client,
writer), EVENTS-020 (sweep), EVENTS-021 (upload, load), EVENTS-022 (shadow,
go-live) build on it in that order.

## Design (settled here; the brief left these open)

- **Package `backend/app/results/`**, not a module of `events/`. It imports
  from `app.events` only `app.events.dataset` (EVENTS-021 adds
  `app.events.upload_check`). It must not import `app.events.schedule`:
  `schedule.py` imports `app.events.models`, so it drags SQLAlchemy models
  into a PC script that never touches the database (brief 38 decision 6).
  That is why ids.py reads the schedule file itself with
  `dataset.read_rows` (`backend/app/events/dataset.py:102`) rather than
  reusing `schedule._read_schedule`.
- **Team table keyed on balldontlie's team id, checked by abbreviation.**
  Brief 38 says "a fixed balldontlie id → nba.com id table"; its API part
  says "keyed on `abbreviation`". Both, then: the id is the key, and the
  abbreviation the API sends must equal the table's, so a renumbering or a
  reused id fails loudly instead of mapping a game to the wrong team. Take
  the 30 ids from balldontlie's documented `GET /nba/v1/teams` listing
  (`https://docs.balldontlie.io/`). EVENTS-019's first real call confirms
  them; a correction lands there (its allowed paths include `ids.py`).
  balldontlie's abbreviations are expected to equal nba.com's as
  `dataset.TEAMS` has them (`BKN`, `CHA`, `GSW`, `NOP`, `NYK`, `PHX`, `SAS`,
  `UTA`, `WAS`); the test pins it.
- **Copy fields kept as raw text.** The writer (EVENTS-019) copies city,
  name, arena, label, sub-label and series text into the Kaggle-shaped files,
  and must produce byte-equal files on every rebuild. Raw strings avoid a
  parse-and-reformat that could change `"Game 2"` or `"5.0"`. Team city and
  name come from the schedule row, not from `dataset.TEAMS`: `TeamRow.name`
  is the whole name ("Portland Trail Blazers"), with no city/name split, and
  Kaggle writes the Clippers' city as "LA".
- **Match on the ET tip-off date** derived from the API's aware `datetime`
  with `zoneinfo`, never the API's `date` field and never a fixed offset. A
  22:30 game that ends at 01:10 is still the earlier day.
- **Errors, not sentinels.** `UnmatchedGame` and its subclasses are
  exceptions so the sweep (EVENTS-020) reports the game and writes nothing.

## The schedule file's shape

`backend/tests/fixtures/nba_data/LeagueSchedule25_26.csv`, 17 columns:
`gameId,gameDateTimeEst,gameDay,homeTeamId,awayTeamId,homeTeamName,homeTeamCity,awayTeamName,awayTeamCity,arenaName,arenaCity,arenaState,gameLabel,gameSubLabel,gameSubtype,seriesGameNumber,weekNumber`.
Mind the capital T (`homeTeamId`) against `Games.csv`'s `hometeamId`. The
rules ids.py mirrors are `schedule.py`'s (`backend/app/events/schedule.py:189`
`_read_schedule`, `:235` `_parse_row`, `:253` `_team`): 0 or blank team is
undecided, `00:00:00` is a start not set, the prefix decides the type, the
season comes from the id.

## Traps

- **Windows has no time-zone database.** `ZoneInfo("America/New_York")`
  raises `ZoneInfoNotFoundError` on the PC without the `tzdata` package. The
  Director adds `tzdata` (Windows marker) to `backend/pyproject.toml` in the
  spec PR; the PC's venv needs `pip install -e ".[dev]"` again after it. CI
  runs Linux containers with a system tz database, so CI cannot catch this.
- `aware_dt + timedelta(...)` with a `ZoneInfo` tzinfo is wall-clock
  arithmetic. Not used here, but EVENTS-020 depends on getting it right.
- Postponed games move date and sometimes id in the next schedule file. The
  matcher has no memory: it matches against whatever file it is given.
- Roles: tests `test_agent`, `app/results/` `code_agent`, the two module docs
  `context_maintainer`.

## Director follow-ups

`wiki/CodeContext/Standards/gof-patterns.md` "Adapter: no use today" becomes
true with EVENTS-019, not here. `wiki/GeneralContext/index.md`'s module map
gains `0x02e` when the track ends.

---
type: reference
---

# 0x02e — Events: the results scraper

**Agent-facing.** Part of [[0x02-events]] (index, the attachment interface and resolved decisions).

## The package (`EVENTS-018`)

`backend/app/results/` is the results scraper ([[wiki/GeneralContext/Decisions/0047-results-scraper-second-source|ADR 0047]]). It puts a game's final score on the schedule tab the night it is played, using balldontlie's free tier. It runs on the human's PC, not in the deployed app, and never touches the database. **Connection rule:** from `app.events` it imports only `app.events.dataset`, never `app.events.models`, `app.db`, SQLAlchemy or another module's service. It does not import `app.events.schedule` either, because that file imports the models. `tests/results/test_ids.py` parses every `app/results/*.py` with `ast` to pin this. Today the package holds `ids.py` only; the client, the writer, the sweep and the upload come in `EVENTS-019`–`EVENTS-022`.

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

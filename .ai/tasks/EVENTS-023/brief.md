# EVENTS-023: the events read interface for predictions

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Track 39 deliverable 2. `predictions/` needs a game's result, its current
tip-off, the coming games and the played history, and the connection rule
(`0x00-architecture.md`) forbids it to import `app.events.models` or query
`games`/`scheduled_games`. ADR 0037 says it reaches them "through new
`app.events.service` functions". Callers:

- `game_outcomes`: the pick lock and the 404 in `PREDICTIONS-003`, the void
  and won/lost decisions in `PREDICTIONS-004`, `GET /predictions/games/{id}`
  in `PREDICTIONS-005`.
- `upcoming_games`: the forecasts for the next 7 days (`PREDICTIONS-009`).
- `final_games`: the Elo replay (`PREDICTIONS-007`/`008`).

## Design

The shape is `0x02-events.md` "The attachment interface": plain functions on
an injected `Session`, frozen dataclasses, ids absent rather than errors,
fixed query counts. Put them after `season_schedule` in `service.py`
(`app/events/service.py:1632`), in a section headed
`# ---- predictions (EVENTS-023)`.

```python
EASTERN = ZoneInfo("America/New_York")

def eastern_instant(naive: datetime) -> datetime:
    if naive.tzinfo is not None:
        raise ValueError("expected a naive US Eastern datetime")
    return naive.replace(tzinfo=EASTERN, fold=0).astimezone(UTC)
```

- **Why events owns the conversion.** "`date` is naive US Eastern" is an
  events fact (`0x02a`, `0x02b` "The schedule"). Every consumer getting an
  aware `starts_at` means the rule is written once. Never a fixed −5 h.
- **Both `date` and `starts_at`.** Every dataclass carries the stored naive
  Eastern `date` (the Elo replay, `PREDICTIONS-007`, orders and dates games
  by it) and the aware `starts_at` (the pick lock and settlement compare it
  with the database clock).
- **`time_tbd`.** The loader stores a time-TBD game at 00:00 on its date, so
  `starts_at` is already 00:00 Eastern, which is exactly ADR 0039's lock for
  such a game. The flag is kept so the caller can say so.
- **`game_outcomes`, two statements:** `select(Game).where(Game.nba_game_id.in_(ids), Game.completed)`,
  then `select(ScheduledGame).where(ScheduledGame.nba_game_id.in_(remaining))`.
  The second runs even when every id was final (use the full id list minus
  the found ones; an empty `IN` is fine in SQLAlchemy 2), so the count is a
  constant 2. Each joins its teams the way `game_final_previews` does
  (`aliased(Team)` twice; outer joins for `scheduled_games`, whose teams can
  be null) and builds `TeamRef` with `_team_ref`, so the outcomes carry
  `home_team`/`away_team` refs (id, name, abbreviation) as the track-40
  consumers (the void notification, `pick_previews`) need. `upcoming_games`
  and `final_games` carry bare team ids (the Elo replay keys ratings by id).
- **`upcoming_games`, one statement:** convert `start`/`end` to naive Eastern
  (`start.astimezone(EASTERN).replace(tzinfo=None)`) for the `WHERE` on
  `scheduled_games.date`, add `~exists().where(Game.nba_game_id == ScheduledGame.nba_game_id)`
  (season_schedule's own clause), both team ids not null. The index
  `ix_scheduled_games_season_date` leads with season, so this is a scan of
  ~1,200 rows a season: fine.
- **`final_games`, one statement:** `Game.season >= from_season` (text
  compare works for `YYYY-YY`), `Game.completed`, ordered by `Game.date`,
  `Game.nba_game_id`. ~28,000 rows for 2003-04 on, a few MB in memory.
  Validate the season with the existing helper in `app/events/dataset.py`
  if one fits, else a regex and the consecutive-year check.

## Traps

- **The November switch is ambiguous at 01:00–02:00, and the March switch
  skips 02:00–03:00.** `fold=0` takes the first reading. No game starts
  then; the tests pin evening games and midnight (TBD) games on both 2027
  switch days: 2027-03-14 and 2027-11-07. 2027-11-07 is in the 2027-28
  season; the fixture rows just say so.
- **`Game.completed` is a hybrid** (`home_score + away_score > 0`): use it in
  the query, so a 0–0 row never reads as a result.
- **Windows.** zoneinfo needs `tzdata` there; it is already a
  `sys_platform == 'win32'` dependency in `pyproject.toml`. The container has
  system zone data.
- Build fixtures with `tests/events/players_support.py` (`add_team`,
  `add_game`, `recorded_statements`) and add `ScheduledGame` rows directly.
- Roles: tests `test_agent`, `service.py` `code_agent`, `0x02` `context_maintainer`.

## Director follow-ups

None.

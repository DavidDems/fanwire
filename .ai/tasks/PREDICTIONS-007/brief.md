# PREDICTIONS-007: the `PredictionModel` Strategy, `EloMov1`, and the 538 margin check

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Track 41 (`wiki/GeneralContext/Prompts/41-predictions-3-elo-model.md`)
gives "Our prediction" its first model. The model table is in
`41-elo-model-spec.md`; the human's answers are ADR 0039 (no tuning on scored
seasons, one version per key) and ADR 0040 items 8-11. This unit is pure
computation: it reads nothing from the database and writes nothing. 008
scores it, 009 runs it in the batch, 010 serves the record.

## Design

- **Package `app/predictions/forecasting/`** (new): `base.py` holds the
  dataclasses and the Protocol, `elo.py` holds the constants, the pure
  functions and `EloMov1`. The name `forecasting` keeps the Strategy apart
  from the ORM row for `prediction_models` that PREDICTIONS-002 defines in
  `app/predictions/models.py`. If 002 named that ORM class `PredictionModel`,
  import it under an alias wherever both meet (009). Don't rename either here.
- **Inputs are EVENTS-023's dataclasses.** `final_games(session, from_season)`
  and `upcoming_games(session, start, end)` live in `app.events.service`, and
  this unit imports only their types, never `app.events.models`. Fields used:
  - final game: `nba_game_id`, `season` ("2005-06"), `date` (naive US
    Eastern datetime), `game_type` (`regular`/`cup-final`/`play-in`/
    `playoffs`), `home_team_id`, `away_team_id` (both `teams.id`), and
    `home_score`, `away_score`;
  - upcoming game: `nba_game_id`, `season`, `date`, `time_tbd`, `game_type`,
    `home_team_id`, `away_team_id` (both non-null: `upcoming_games` returns
    only games with both teams decided).
  If EVENTS-023 landed with different class names, use them; if it lacks a
  field above, stop and report: that is an EVENTS-023 follow-up, not a
  workaround here. Tests build these dataclasses directly (no database):
  that is the point of plain data.
- **One code path for walk-forward and live.** `replay` walks games in
  (`date`, `nba_game_id`) order. For each game it computes the pre-game ratings
  (start rule, then carryover), calls the same internal function `predict`
  uses to make the `Forecast`, then applies the update. So `RatedGame.forecast`
  is exactly the out-of-sample forecast 008 scores, and the before/after
  ratings are what 009 writes to `team_ratings`.
- **`rating_before` is the post-carryover rating**, the one the forecast used.
  That should match 538's `elo_i` on a team's first game of a season
  (unverified; the script's carryover check confirms or refutes it, and a
  refutation is reported, not worked around).
- **Start rule.** Our data starts in 2003-04, so every team present in the
  first replayed season starts at 1500 (ours, absorbed by the two burn-in
  seasons). A franchise first seen later starts at 1300 (538). In the Kaggle
  data that is Charlotte, `nba_team_id` 1610612766 (`app/events/dataset.py`
  `TEAMS`), whose first game is 2004-05; New Orleans is 1610612740 from
  2003-04. The franchise id carries the rating through renames and moves
  (Seattle to Oklahoma City, New Jersey to Brooklyn) because `teams.id` is per
  `nba_team_id`. 008's backtest prints which teams started at 1300 so the rule
  is checked against the data, not assumed.
- **Neutral floor:** `game_type == "cup-final"` only (v1, the spec's table).
  `app/events/dataset.py` `STORED_GAME_TYPES` is where the four types come
  from; Cup group and knockout games are `regular` and get H = 100.
- **Expected margin** is computed and stored but never shown in v1 (ADR 0040
  item 10). `expected_total` is always None (Elo has no scoring level).

## The worked numbers (computed by the Director, 2026-11-28)

Every value in the criteria was computed with the formulas above in plain
Python. The test file writes them as literals with a comment showing the
arithmetic (for example `# 13**0.8 / (7.5 + 0.006 * 100) = 7.7831 / 8.1`), so
a reader can redo them by hand. `13 ** 0.8` = 7.783137.

| Example | p_home | M | home change | margin |
|---|---|---|---|---|
| 1500 v 1500, home wins by 10 | 0.6401 | 0.9609 | +6.9171 | 3.4965 |
| 1600 v 1450, away wins by 10 | 0.8083 | 1.2972 | -20.9708 | 8.7413 |
| Cup final 1550 v 1500, H = 0, home by 10 | 0.5715 | 0.9978 | +8.5522 | 1.7483 |

## Deliverable 0: the margin formula against 538's data

The article's footnotes (the MOV formula) are missing from the human's paste;
the formula is DiPerna's restatement. `elo_538_check.py` replays each game of
538's `nbaallelo.csv` independently from its own `elo_i`/`opp_elo_i` and
compares to `elo_n`; no sequential replay is needed, so the start and
carryover rules don't affect it.

- **Columns.** Checked against the repository's `nba-elo/README.md` data
  dictionary on 2026-11-28: `gameorder`, `game_id`, `lg_id`, `_iscopy`,
  `year_id` (season, named for the year it ended), `date_game`,
  `is_playoffs`, `team_id`, `fran_id`, `pts`, `elo_i`, `elo_n`, `win_equiv`,
  `opp_id`, `opp_fran`, `opp_pts`, `opp_elo_i`, `opp_elo_n`, `game_location`
  (H/A/N), `game_result`, `forecast`, `notes`. **Not verified against the file
  itself** (nobody has opened it): the header check is what verifies it, and
  exits 2 naming what is missing. Don't parse `date_game` (its format is
  unverified); order by `gameorder`.
- **Each game once:** rows with `_iscopy` 0. A game is two rows, one per team.
- **Perspective.** For an A row, the opponent is home: predicted `elo_n` =
  `elo_i - home_rating_change(opp_elo_i, elo_i, opp_pts, pts, 100)`. For N,
  treat the row's team as home with advantage 0.
- **Range:** `year_id` 2004-2015 by default (2003-04 to 2014-15), all rows,
  about 15,000 games, not "a few hundred": it costs nothing more.
- **Pass mark:** 99.0 % of rows within 0.1. "Match to 0.1" in the spec means
  every row; 99 % leaves room for the odd special game in 538's file without
  hiding a wrong formula (a wrong formula misses most rows). The real rate is
  what gets recorded.
- **Where the file comes from:** the unit's Director downloads
  `nbaallelo.csv` from `github.com/fivethirtyeight/data/tree/master/nba-elo`
  to a folder outside the repo (for example `C:\data\538\`), and runs
  `python scripts/elo_538_check.py C:\data\538\nbaallelo.csv` from
  `backend/` with the venv. CI never sees the file.
- **If it fails:** stop, report the output. The tests pin the formula's
  numbers and `allow_test_edits_during_impl` is false, so a corrected formula
  comes back as a spec amendment with new worked numbers.

## Traps

- **0-0 games.** The track brief says the loader stores 22400627 and
  22400988 as 0-0. It doesn't: `app/events/nba_history.py` (around line 572)
  skips them, and `0x02b-events-loading.md` says so. `Game.completed` still
  defines the rule, and `final_games` should exclude them; replay skips a 0-0
  defensively anyway, and raises on a scored tie, which the NBA never has.
- **Floating comparisons.** Zero-sum is exact (the same `delta` is added and
  subtracted). Other assertions use `pytest.approx(abs=5e-5)` for the 4-place
  numbers.
- **Don't sort by `date` alone**: two games share a date most nights.
- **`inputs` must be JSON-safe** (009 writes it to jsonb): plain floats,
  ints and None; ratings rounded to 4 places.
- **No `random` without a seed** in the order test.
- **Backend proof is CI's backend-test.** These tests need no database, so
  they also run fast directly (`.venv/Scripts/python -m pytest
  tests/predictions/test_elo.py`).
- Roles: tests are `test_agent`; `forecasting/` and the script are
  `code_agent`; `0x09` is `context_maintainer`.

## Director follow-ups

- `wiki/GeneralContext/Prompts/41-elo-model-spec.md` "Sources": record the
  check's result and date (ADR 0040 item 8), and correct the 0-0 line in
  `41-predictions-3-elo-model.md` "Mechanics learned the hard way".
- `wiki/CodeContext/Standards/gof-patterns.md` Strategy: add
  `PredictionModel` (`EloMov1`) beside `ScoringRule`.

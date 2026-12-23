---
type: reference
---

# 0x0A — Ratings: the Fanwire Rating

**Agent-facing.** Code: `app/ratings/`. The product decision is ADR 0058 (Fanwire's own rating, only it ranked, every weight fitted, one method for every season since 1979-80). `params.DEFAULT_PARAMS` are the constants in `constants.py` (`params.FITTED = True`), so the ratings are stored nightly and shown; without that file they are the design's starting values and nothing is stored.

## What it is

- One Elo-scale rating per player and per team. 1500 is the league average of that season, and teams and players share one scale.
- **Inputs, game data only**, read through `app.events.service.rating_games` ([[0x02-events]]):
  - the result and margin;
  - each player's seconds;
  - each player's box-score line (FGM, FGA, 3PM, 3PA, FTM, FTA, OREB, DREB, AST, STL, BLK, TOV, PF, PTS), all of which exist from 1979-80.
- **Plus-minus** (from 1996-97 only, null before; `EVENTS-025`) is a **fitting target, never a per-game input**, so every season is rated the same way.
- **Games that count:** regular season, play-in, playoffs and the Cup final, from 1979-80.

## One game's performance score

For each played line, a **performance score** `G` in points per 100 possessions above the season's league average:

1. **Possessions.**
   - A team's are `FGA − OREB + TOV + 0.44 × FTA`, and the game's are the mean of the two teams'.
   - A line's on-court share is `seconds / (team seconds / 5)`.
   - A line's rate for a stat is `100 × stat / (on-court share × game possessions)`.
2. **Baselines.** League rates per stat from the season's games **before** the one rated: never a later game, and the previous season's for a season's first games.
3. **Box-score value.** `G_box = Σ wₖ × (rateₖ − baselineₖ)`, with fitted weights `wₖ`.
4. **Deviation scale.** Each player's gap to his team's seconds-weighted mean `G_box` is multiplied by `deviation_scale` (3). `reliability_minutes` (0, off) would shrink it for short stints.
5. **Team anchor.** One shift per team per game moves the seconds-weighted mean of its players' `G` the share `anchor` (0.9) of the way to the team's actual net points per 100 possessions (margin capped when `margin_cap` is set).
   - So the result always counts.
   - Defence the box score misses is shared by those on the floor, which is Box Plus/Minus's team adjustment.

## The update

- **Team strength in a game** is the seconds-weighted mean of the ratings of the players who played. A team's displayed rating after a game is that mean over the game's lineup, after the update.
- **`G` in Elo.** `G` converts to Elo at 28.6 Elo per point of game margin, over the game's possessions.
- **Expected.** A player's expected value, from the ratings before the game, is his rating minus the opponent team's seconds-weighted mean rating, plus the home edge `H` for the home side or minus it for the away side (0 on a neutral floor).
- **Change.** `Δr = K × u × s × (G_elo − expected)`, where:
  - `s` is the player's seconds over his team's, so a team's `s` sum to 1;
  - `u = 1 + b × h / (h + seconds seen before the game)`.

  Summed over a team before `u`, the changes equal `K × (actual − expected team margin in Elo)`. (The design wrote `5s`; the spec's property above is the contract, and the factor 5 is a constant `K` absorbs.) `K` acts on a margin measured in Elo (a 10-point margin is 286 Elo), so the starting `K` is 0.3: a team of equal players then moves 0.3 × 0.2 = 6% of its margin surprise.
- **Start.** A player first seen in the first replayed season (1979-80) starts at 1500, and any later player at `R0`, the same for every player.
- **Between seasons.**
  - Before a player's first game of a new season, his rating moves toward 1500 by the carryover share.
  - Then all ratings shift so the mean over the previous season's players, weighted by their seconds, is 1500.
  - With `spread_rescale` on, they are also rescaled to the previous season's spread.
- **Absent players.** A player who skipped a season is moved toward 1500 by the carryover once, at his first game back; the recentring shift applies to every stored rating at every boundary.
- **Spread rescale** (off by default): when on, the first boundary records the seconds-weighted spread of the season it closes, and every later boundary rescales ratings about 1500 to that spread.
- **Provisional** while seconds seen are under `provisional_seconds`.
- **A game is not rated** when a side has no played line or the game has no possessions.
- **Order.** The replay runs in (date, nba_game_id) order and is deterministic.

## Forecasting a game

- `projected_lineup`: each player's mean seconds for the team over its last `N` games before the game, counting 0 for a game missed. There is no injury feed.
- `lineup_probability`: `p_home = 1 / (1 + 10^(−t(T_home + H − T_away)/400))`, `t` the `forecast_temperature` (0.9). It changes forecasts, never a rating.

## The code

- `params.py`: `RatingParams` (frozen; `weights` maps a stat name of `STAT_NAMES` to its weight, a missing one weighs 0), `DEFAULT_PARAMS`, `FITTED`.
- `computation.py`: the pure formula. `team_possessions`, `game_possessions`, `on_court_share`, `stat_rate`, `LeagueRates` (the baselines: league rate per stat from the games added so far), `performance_scores` (G with the team anchor), `elo_from_g`, `expected_elo`, `uncertainty`, `game_updates` (the changes, before they are applied), `season_boundary`, `weighted_spread`. A baseline is a constant for every line of a game, so the anchor cancels it within a team; it is kept so G reads against the league average.
- `replay.py`: `Replayer` (live state: `step(game)`, `forecast(game)`, `rating_of(player, season)`) and `replay(games, params) -> RatingRun`. Games run in (date, nba_game_id) order, so a later game never changes an earlier game's numbers. Baselines come from the season's earlier games, or the previous season's for a season's first games.
- `run.py`: `RatingRun` holds `players` (a `PlayerPoint` after each of a player's games: rating, seconds seen, provisional, G), `teams` (a `TeamPoint` after each game), `seasons` (end and peak per player-season) and `lineups` (each team's seconds by game, for the projection).
- `forecast.py`: `lineup_probability(home, away, params, neutral=False)` and `projected_lineup(team_id, before_game, run, params)`.
- Reads games only through `app.events.service.rating_games` ([[0x02-events]]).

**Timing.** A replay of 60,000 synthetic games of 20 lines each (`tests/ratings/test_scale.py`) took about 8.6 s on the development machine; the test fails over 30 s. No dependency beyond the standard library.

## Storage and the refresh (`RATINGS-003`)

- **Tables** (`app/ratings/models.py`, migration `b4d8f2a6c0e9`; ratings `numeric(7,2)`; bigint identity keys): `player_ratings` (one row per player: rating, provisional, seconds seen, last nba game id and season, peak rating and season counted from 1981-82, null for a player who played only the two burn-in seasons), `player_season_ratings` (player, season, the team of his last game that season, end and peak rating, seconds; indexed by season and end rating) and `team_season_ratings` (team, season, the rating after its last game, games; indexed by season and rating). There is no per-game history table: add one when a page needs it.
- **Grants** (`c7e1a5b9d3f6`): the runtime login's default privileges on a new table are SELECT and INSERT, so this grants UPDATE and DELETE on the three. `tests/test_database_authority_ratings.py` runs the refresh as that login.
- `app.ratings.service.refresh_ratings(session, *, params=None) -> RatingsRefreshReport`: one replay of every game from 1979-80 (`replay(..., detail=False)`: each player's last point and the season aggregates only), then per table the difference from the stored rows: equal rows untouched, changed ones updated, missing ones inserted, absent ones deleted. Each table takes at most three statements, whatever its size: the rows travel as arrays and `unnest` server-side. It never commits and logs one line starting `fanwire-rating:`. With `params=None` it uses the fitted constants and raises `RatingsNotFittedError` while `params.FITTED` is False; passing `params` is for tests and local measuring.
- **The batch.** `predictions.batch_handler.run_ratings_step` runs it after the forecast step committed, in its own transaction, under the same lock; see [[0x09-predictions]]. `scripts/ratings_refresh.py` runs it by hand under that lock (`--unfitted` measures with the starting values against a local database).
- **Measured cost.** On 60,000 synthetic games of 20 lines each on the development machine (`tests/ratings/test_scale.py`'s generator): the light replay 7.5 s, the diff 0.1 s, peak memory 409 MB of which the games themselves are 382 MB. The real figures (the read, the first refresh) come from `scripts/ratings_refresh.py --unfitted` on the full local load and are in the PR. `PredictionsBatch` has 300 s and 1024 MB, so on these numbers the step is well under 60 % of the time and about 40 % of the memory; the real load decides.

## The routes (`RATINGS-004`)

`app/ratings/routes.py`, prefix `/ratings`, public and read-only, `Cache-Control: public, max-age=300` on all (the data changes once a night), a fixed number of statements each (tests count them; at most 6). Names and team eras come from `app.events.service` (`player_names`, `team_eras`), never its tables. Ratings are whole numbers on the wire.

- `GET /ratings/players?scope=current|season|all-time&season=&include_provisional=false&limit=50&offset=0` → `{scope, season, total, items[{rank, player_id, name, rating, team_id, team_abbreviation, season, seconds, provisional}]}`. `current`: players whose last season is the latest or the one before, by current rating, `seconds` the seconds seen. `season`: that season's end ratings (`season` required, and known). `all-time`: peak ratings with the peak season, from 1981-82 only. Rank is `RANK()`: ties share one. Provisional players are left out unless asked. `limit` 1-100, `offset` 0-100000; a bad scope, season or bound is 422. No ratings stored yet: an empty list.
- `GET /ratings/players/{player_id}` → rating, provisional, rank among current players (null when provisional or not current), peak and season, seconds and one row per season, newest first. A player with no rated game: null rating, no seasons. Unknown id: 404.
- `GET /ratings/teams?season=` → `{season, items[{rank, team_id, name, abbreviation, rating, games}]}` with the era's name; the latest season when omitted.
- `GET /ratings/method` → version, the inputs, the fitted `RatingParams`, `fitted`, the fit/validation/report windows, fit date, dataset download date and plus-minus weight, and the report window's lineup scores against elo-mov-1 (`REPORT_SCORES`, written by the fit into `constants.py`). While unfitted: the starting values, `fit` and `scores` null.
- **Security and cost review.** Public reads of stored aggregates; every query parameter is typed, bounded or pattern-checked and bound by the driver, there is no free text, no per-caller state and no write. Deepest page 100,000 + 100 rows by index. The rank window and total come in the one statement.

## The evaluator and the fit (`RATINGS-002`)

- `evaluate.py`: `evaluate(candidate, games, windows, *, baseline=None, seed=0, open_sealed=False) -> EvaluationReport`. A *candidate* has a `description` and `walk_forward(games)`, which returns the forecast (P(home wins), or `None`) made before each game, from earlier games only. Candidates: `LineupCandidate(params)` (this module), `EloMov1Candidate()` and `team_model.TeamEloCandidate(margin=, back_to_back=, rolling_home=)`; with every switch off the last is `elo-mov-1` formula for formula. The report holds log loss, Brier, accuracy and calibration per window (`fit`, `validation`, `report`), per season and per game type, the games skipped for want of a forecast, and, against a baseline, the report window's mean differences with a paired season-block bootstrap interval for Brier (2,000 resamples, seeded, so the same call gives the same report).
- **Sealed seasons.** `Windows.sealed` names seasons the search must never see. `evaluate` raises `SealedSeasonError` if the windows score one, unless `open_sealed=True`; every opening is logged (logger `app.ratings.evaluate`, level WARNING) with the candidate's description. A sealed season the windows do not score is withheld from the candidate entirely, as is every season after the last scored one. The v1 fit seals nothing; the later AI model search seals its final window (ADR 0058 item 8).
- `fit.py`: `fit(games, windows, ...)`, a coordinate search with ridge shrinkage toward `STARTING_PARAMS`. The objective is the lineup forecast's log loss on the fit seasons plus `pm_weight` times the share-weighted squared gap between each line's G and its plus-minus per 100 possessions (1996-97…2004-05, normalised by the plus-minus's own energy), plus the ridge. `pm_weight` is chosen from `DEFAULT_PM_WEIGHTS` by fitting each on the fit seasons outside the validation window and scoring log loss on the validation seasons. The two discrete constants (`margin_cap`, `spread_rescale`) are tried as alternatives after the search; `provisional_seconds` is not fitted because it does not change a forecast.
- `report.py` renders the wiki pages [[0x0Ab-ratings-fit-results]] and, for the human's approval, [[0x0Ac-ratings-spot-check]].
- The track 57 rule experiments (anchor, deviation scale, forecast temperature, the availability oracle) are in [[0x0Ad-ratings-experiments]].
- **Era drift.** The fit's validation seasons are the latest inside the fit window, and the report scores 2005-06…2025-26 separately (research Finding 2).

### How to rerun the fit

On a machine with the full local load, from `backend/`, with `DATABASE_URL` set:

```
python scripts/ratings_fit.py --data-from-db --downloaded <dataset download date> --report-out ../wiki/CodeContext/Modules/0x0Ab-ratings-fit-results.md
```

**A full fit starts from the design's values and does not search `anchor`, `deviation_scale`, `reliability_minutes` or `forecast_temperature`, so on its own it drops the committed rule.** To score and write a rule chosen elsewhere, start from the committed constants and search nothing (`--set` takes any field; `--parameters` a list to refit from there):

```
python scripts/ratings_fit.py --data-from-db --downloaded 2026-12-21 --parameters none --pm-weights 0 --set deviation_scale=3 --set anchor=0.9 --set home_edge=85 --set uncertainty_h=15000 --set forecast_temperature=0.9 --fit-to 2014-15 --validation-from 2015-16 --validation-to 2024-25 --report-from 2025-26 --report-to 2026-27 --report-out ../wiki/CodeContext/Modules/0x0Ab-ratings-fit-results.md
```

That command wrote the committed constants. On Windows set `PYTHONUTF8=1` first, or printing the report fails.

The script writes `app/ratings/constants.py` (plain literals: `FITTED`, the windows, `DATASET_DOWNLOADED`, `FITTED_ON`, `PM_WEIGHT`, `OBJECTIVE`, `PARAMS`) and prints the report. `app.ratings.params` then makes `DEFAULT_PARAMS` the fitted values and `FITTED` True.

## Fitting

Every constant (`wₖ`, `K`, `H`, `R0`, the carryover, `b`, `h`, `provisional_seconds`, `margin_cap`, `spread_rescale`, `N`) is chosen by how well it predicts games, none by taste. The box-score weights, `K`, `R0`, the carryover, `b` and `N` come from the search below; the rule's own constants (`deviation_scale`, `anchor`, `H`, `h`, `t`) from the experiments in [[0x0Ad-ratings-experiments]], chosen on 2015-16…2024-25:

- **Objective.** The walk-forward log loss of the lineup forecast on fit seasons 1981-82…2004-05. On 1996-97…2004-05 it adds a term for agreement between `G` and each line's plus-minus per 100 possessions, weighted on validation seasons inside the fit window, with ridge shrinkage.
- **Report.** 2025-26 and 2026-27 to the download date, the only seasons that chose nothing: 1,742 games, so the interval is wide.
- **Era check.** Each season's rating spread, and the share of the all-time top 100 peak ratings per decade, must not jump at 1996-97 or at any rule change.
- **Human gate.** The human decides when constants go live, with the spot-check lists ([[0x0Ac-ratings-spot-check]]).

The design's reasons and the research behind it are the human's documents (ADR 0058). A worker needs only this file.

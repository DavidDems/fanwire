---
type: reference
---

# 0x0A — Ratings: the Fanwire Rating

**Agent-facing.** **Built by `RATINGS-001`** as `app/ratings/` (pure computation, nothing stored or served yet); each later unit keeps this file current. The product decision is ADR 0058 (Fanwire's own rating, only it ranked, every weight fitted, one method for every season since 1979-80). The constants in `params.DEFAULT_PARAMS` are the design's starting values (`params.FITTED = False`) until `RATINGS-002` replaces them.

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
4. **Team anchor.** One shift per team per game makes the seconds-weighted mean of its players' `G` equal the team's actual net points per 100 possessions (margin capped when `margin_cap` is set).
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
- `lineup_probability`: `p_home = 1 / (1 + 10^(−(T_home + H − T_away)/400))`.

## The code

- `params.py`: `RatingParams` (frozen; `weights` maps a stat name of `STAT_NAMES` to its weight, a missing one weighs 0), `DEFAULT_PARAMS`, `FITTED`.
- `computation.py`: the pure formula. `team_possessions`, `game_possessions`, `on_court_share`, `stat_rate`, `LeagueRates` (the baselines: league rate per stat from the games added so far), `performance_scores` (G with the team anchor), `elo_from_g`, `expected_elo`, `uncertainty`, `game_updates` (the changes, before they are applied), `season_boundary`, `weighted_spread`. A baseline is a constant for every line of a game, so the anchor cancels it within a team; it is kept so G reads against the league average.
- `replay.py`: `Replayer` (live state: `step(game)`, `forecast(game)`, `rating_of(player, season)`) and `replay(games, params) -> RatingRun`. Games run in (date, nba_game_id) order, so a later game never changes an earlier game's numbers. Baselines come from the season's earlier games, or the previous season's for a season's first games.
- `run.py`: `RatingRun` holds `players` (a `PlayerPoint` after each of a player's games: rating, seconds seen, provisional, G), `teams` (a `TeamPoint` after each game), `seasons` (end and peak per player-season) and `lineups` (each team's seconds by game, for the projection).
- `forecast.py`: `lineup_probability(home, away, params, neutral=False)` and `projected_lineup(team_id, before_game, run, params)`.
- Reads games only through `app.events.service.rating_games` ([[0x02-events]]).

**Timing.** A replay of 60,000 synthetic games of 20 lines each (`tests/ratings/test_scale.py`) took about 8.6 s on the development machine; the test fails over 30 s. No dependency beyond the standard library.

## Fitting

Every constant (`wₖ`, `K`, `H`, `R0`, the carryover, `b`, `h`, `provisional_seconds`, `margin_cap`, `spread_rescale`, `N`) is fitted, none set by hand (`RATINGS-002`):

- **Objective.** The walk-forward log loss of the lineup forecast on fit seasons 1981-82…2004-05. On 1996-97…2004-05 it adds a term for agreement between `G` and each line's plus-minus per 100 possessions, weighted on validation seasons inside the fit window, with ridge shrinkage.
- **Report.** 2005-06…2025-26, the same games as `elo-mov-1`'s stored record ([[0x09c-predictions-backtest-results]]).
- **Era check.** Each season's rating spread, and the share of the all-time top 100 peak ratings per decade, must not jump at 1996-97 or at any rule change.
- **Human gate.** The human reviews a spot-check list before anything is stored.

The design's reasons and the research behind it are the human's documents (ADR 0058). A worker needs only this file.

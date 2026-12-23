---
type: reference
---

# The rating model — how it is fitted, what worked and what did not

Everything measured so far about fitting the Fanwire Rating, for whoever searches for a better model next. The formula is [0x0A-ratings](../../CodeContext/Modules/0x0A-ratings.md), the reasons for its shape are [fanwire-rating-design](fanwire-rating-design.md), and the research before any code is [ratings-research](ratings-research.md). How to run a large search is [rating-model-search](rating-model-search.md). The raw experiment tables and the constants arrive with PR #394 (`wiki/CodeContext/Modules/0x0Ad-ratings-experiments.md`, `backend/app/ratings/constants.py`).

## In short

- A lineup of player ratings forecasts games better than team Elo, and a simple change (`deviation_scale`) made the player lists far more believable.
- **Most of the forecast gain over `elo-mov-1` is not about players.** Team Elo gets about 60 % of it on 2015-16…2024-25, and nearly all of it since, from a home edge that follows the league. Any new model must be compared with a team Elo fixed that way, or it will claim credit for the fix.
- The weakest parts are the hand-shaped box-score credit, one constant home edge for 46 seasons, and a rating spread that keeps growing.

## The algorithm

One replay runs every game since 1979-80 in date order, about 56,900 games. For each game:

1. **Raw score.** Each player's 14 box-score counts become rates per 100 possessions on court, and a weighted sum gives his raw score.
2. **Deviation scale.** His gap to his team's minutes-weighted mean is multiplied by `deviation_scale`.
3. **Anchor.** Every player on a team is shifted by the same amount, moving the team's mean the share `anchor` of the way to its real net rating. The box score decides who gets credit; the result decides how much there is.
4. **Update.** The score, in Elo, is compared with what the player's rating and the opponent's strength expected. The rating moves by `K` × the uncertainty multiplier × his share of the minutes × the surprise.
5. **Season boundary.** Ratings move toward 1500 by the carryover, are recentred at 1500, and are rescaled to the spread at the end of 1979-80.

**The forecast** is team Elo's formula, on teams made of the players' ratings weighted by projected minutes (their mean over the team's last `N` games), plus the home edge, times the temperature.

### The constants

| Constant | First fit | Best rule | How the best rule's value was chosen |
|---|---|---|---|
| 14 box-score weights | fitted | same | Coordinate search, 1981-82…2004-05 |
| `K` | 0.25 | 0.25 | Search; retuned to 2014-15, unchanged |
| `R0`, a new player's start | 1437.5 | same | Search |
| carryover | 0.85 | 0.85 | Search; 0.6 to 0.9 score alike |
| uncertainty `b`, `h` | 1.25, 20,000 s | 1.25, 15,000 s | Search |
| projection games `N` | 6 | 6 | Search |
| home edge `H` | 100 | 85 | Search to 2014-15 |
| spread rescale | on | on | Tried both ways |
| `deviation_scale` | 1 | 3 | Grid, on 2015-16…2024-25 |
| `anchor` | 1 | 0.9 | Grid, on 2015-16…2024-25 |
| forecast temperature | 1 | 0.9 | Sweep, on 2015-16…2024-25 |

The weights, per 100 possessions: steals 0.6, assists 0.45, offensive rebounds 0.4, points 0.35, defensive rebounds 0.3, blocks 0.3, threes made 0.1, field goals and free throws made 0.05 each, threes attempted 0, free throws attempted −0.05, field goals attempted and fouls −0.15 each, turnovers −0.6.

### How the fit works

- **Objective.** Log loss of the lineup forecast, each game forecast only from earlier ones. Two extras: agreement between a player's game score and his plus-minus (1996-97 on), and a ridge pull toward the design's starting values.
- **Search.** Coordinate search: move one constant a step, keep the best improvement, halve the steps when nothing moves. Standard library only.
- **Plus-minus chose nothing.** Its weight came out as 0: four weights from 0 to 0.05 scored 0.60657 to 0.60667 on validation.
- **Reporting.** Brier score against `elo-mov-1` on the same games, with a bootstrap interval that resamples whole seasons.

## Where the gain comes from

Change in Brier score against `elo-mov-1`; negative is better. The first window chose the rule. The second chose nothing, but has only 1,742 games.

| Model | 2015-16…2024-25 (12,846 games) | 2025-26 to 2026-12-21 |
|---|---|---|
| First fit | −0.00197 | −0.00188 |
| First fit, `H` 85 | −0.00370 | −0.00432 |
| First fit, `H` 85, temperature 0.9 | −0.00418 | −0.00486 |
| **Best rule** | **−0.00454** | **−0.00582** |
| Best rule, `H` 100 | −0.00312 | −0.00371 |
| `elo-mov-1` with a rolling home edge | −0.00288 | −0.00550 |
| The same with a back-to-back penalty | −0.00359 | −0.00573 |

Head to head, the best rule beats team Elo with a rolling home edge by 0.00166 on the first window (interval 0.0007 to 0.0026). On the second the lead is 0.00032 and the interval includes zero. **So the player model's forecasting advantage over a well-calibrated team Elo is real on ten seasons, small, and not confirmed on the newest games.**

## What worked

1. **A lower home edge.** Home teams won about 60 % of regular-season games through 2018-19, and 54-55 % in most seasons since. Changing only `H` in the best rule, on 2015-16…2024-25: 85 gives −0.00454, 70 −0.00535, **55 −0.00554**, 40 −0.00509. This was measured after the rule was chosen, so 85 is still in use.
2. **`deviation_scale` 2 to 4.** The share of All-Stars in each season's top 20 rises from 54 % to 71 %, and the MVP is in the top 5 in 91 % of seasons, not 80 %. The forecast improves too, then degrades from about 6. The likely reason: the anchor gives everyone on a good team the same lift, so without the multiplier a bench player on a great team outranks a star on a poor one.
3. **A softer probability scale.** The model is overconfident by 0.03 to 0.06 in recent seasons. Temperature 0.9 was best on both windows, of six values from 0.6 to 1.1.
4. **Era-normalised all-time lists.** Measuring each season in units of that season's own spread, then averaging a player's best five, puts 92 % of the top 50 at six or more All-Star selections. Raw peaks manage 80 %.
5. **Knowing who plays.** Forecasting from the players who really played improves the best rule by a further 0.0031, and the first fit by 0.0018. It is an upper bound, because it also sees coaches' rest decisions. Better player ratings make an injury list worth more.

## What did not work

| Idea | Result |
|---|---|
| Shrinking short stints (`reliability_minutes` 0.1 to 1) | Worse on every measure, steadily |
| `anchor` 0.5 or lower | Better lists than the first fit, but no better than `elo-mov-1` at 0.5 and far worse at 0.25 (+0.0079) and 0 (+0.0200) |
| `anchor` 0.75 with `deviation_scale` 3 to 6 | Worse than either change alone, but not a fair test: these kept `H` at 100 (see Traps) |
| `deviation_scale` 8 | The most All-Stars in the top 20 (73 %), but the forecast gain over `elo-mov-1` is gone |
| Refitting all 14 weights with `deviation_scale` 3 | −0.00266, against −0.00279 without |
| Carryover 0.6 to 0.9, spread rescale off | No change |
| Margin cap 15 or 25 | 15 cuts overconfidence to 0.01, little else; with `deviation_scale` 4 it hurts |
| Five search sweeps, not three | −0.00251 against −0.00352: it overfits the tuning seasons |
| Tuning to 2018-19, not 2014-15 | The same constants |
| Team rating on margin instead of result (`team_model.py`) | +0.02 to +0.03, every season worse. That is a scale fault in this version, not evidence against the idea: the research version, scaled properly, gained 0.0004 |

## Traps in these results

- **The rule comparison is confounded by the home edge.** The search left `H` at 100 for `deviation_scale` alone, and moved it to 85 for `anchor` 0 to 0.75 alone, for `anchor` 0.9 with `deviation_scale` 3, and for the margin cap of 15. The move is worth about 0.0015 by itself, so **whether `anchor` 0.9 helps at all is not established.** That a low `anchor` fails is safe: it failed with the advantage. Repeat the grid with the home edge fixed or rolling.
- **54 configurations were compared on 2015-16…2024-25**, so its best score flatters the winner.
- **2025-26 and 2026-27 to 21 December are no longer sealed.** Three finalists, a six-value temperature sweep and the comparison above have been scored on them.
- **The awards are not ground truth.** Voters reward scoring and winning, so a model can be right and disagree. They were never fitted to, and should not be.
- **The search is local.** It moves one constant at a time from one start, so interacting constants can hide a better region.

## Open questions

1. **Why does the spread grow?** The end-of-season spread rises from 175 Elo in 1979-80 to 250 in 2025-26, and the spread of single-game scores rose from 14.4 to 17.0. The rescale does not hold it, because it sets the spread at the start of a season and the growth happens within one. Three-point variance, pace and shorter rotations are untested guesses.
2. **Defence** is almost invisible: only steals, blocks, defensive rebounds and the team anchor carry it.
3. **Is the difference between eras real?** 29 of the top 100 raw peaks are from the 2020s. No measurement separates better players from a wider scale.
4. **Players returning from a long absence** keep a rating pulled toward 1500 once, however long they were out.

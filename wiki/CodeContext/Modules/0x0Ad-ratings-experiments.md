---
type: reference
---

# 0x0Ad — Ratings: rule experiments (track 57)

**Agent-facing.** An overnight search for a rating rule whose player lists and game forecasts are both better than the committed fit ([[0x0Ab-ratings-fit-results]], [[0x0Ac-ratings-spot-check]]; the design is [[0x0A-ratings]]). The last row of the results table, with temperature 0.9, is the rule in `constants.py`. "Committed" below means the first fit, which it replaced. Run on 2026-12-22 against the full 1979-80 to 2026-27 load (dataset downloaded 2026-12-21).

## Why

The committed fit's era check showed the end-of-season spread climbing from about 130 to 186 Elo by 2025-26, the all-time list leaning on the 2020s (37 of the top 100 peaks), and bench players on strong teams rating above stars. Cause, found by reading `performance_scores`: every player on a team gets the same additive shift so the team's mean G equals its margin, so a bench player inherits the team's success and only the box-score weights separate him from a star. The owner also wants the rating less tied to the team's result, so that injuries can move a forecast through who is in the lineup.

## Method

- **Windows.** Tuned on 1981-82 to 2014-15 (log loss of the lineup forecast). Scored on 2015-16 to 2024-25 against `elo-mov-1`, replayed over the same games (paired season-block bootstrap, 95% interval). 2025-26 and 2026-27 (partial) were **sealed**: opened once, for three finalists, never used to rank anything.
- **Rule variants** (`RatingParams`, each off at its default, so `constants.py` stays valid): `anchor` (share of the team's margin gap every player is shifted by; 1 is committed), `deviation_scale` (multiplies each player's gap to his team's box-score mean), `reliability_minutes` (shrinks the gap of low-minute lines), `forecast_temperature` (multiplies the forecast's Elo gap). Also tried: margin cap, carryover, spread rescale off, and refitting every weight.
- **Search.** Coordinate search of k, carryover, uncertainty b and h, home edge (and the rule's own parameter) from the committed weights, three sweeps. Five sweeps overfit the tuning window (-0.00251 against -0.00352).
- **Outside yardstick** (a readout only, never fitted): `PlayerAwards.csv`. Current track: in each season's top 20 (1,000+ minutes), the share who were All-Stars; the mean percentile of All-NBA picks; whether the MVP is in the top 5. All-time track: players' best seasons in units of that season's own spread (era-normalised), scored by decade balance and by how many of the top 50 have 6+ All-Star selections.
- **Floor.** A rule is *ranked* only if it beats `elo-mov-1` on the report window with the interval below 0.

Tools: `backend/scripts/ratings_experiments.py` (one result file per config, resumable), `ratings_summary.py`, `ratings_oracle.py`, `ratings_diagnose.py`, `ratings_yardstick.py`.

## Results (report window 2015-16 to 2024-25, 12,846 games)

dBrier is against `elo-mov-1` (negative is better); AS@20 is the All-Star share of each season's top 20; MVP5 is the share of seasons with the MVP in the top 5.

| Rule | dBrier | 95% interval | Seasons better | AS@20 | AllNBA pct | MVP5 | Top-50 with 6+ All-Star |
|---|---|---|---|---|---|---|---|
| committed (baseline) | -0.00197 | -0.0024 to -0.0015 | 10/10 | 0.54 | 0.83 | 0.80 | 0.74 |
| retune k, carryover, u, home edge | -0.00203 | -0.0024 to -0.0016 | 10/10 | 0.53 | 0.83 | 0.80 | 0.74 |
| anchor 0.75 | -0.00265 | -0.0036 to -0.0015 | 9/10 | 0.56 | 0.84 | 0.77 | 0.76 |
| anchor 0.5 | +0.00068 | -0.0006 to +0.0023 | 3/10 | 0.59 | 0.86 | 0.75 | 0.78 |
| anchor 0.25 | +0.00791 | +0.0058 to +0.0103 | 0/10 | 0.64 | 0.87 | 0.75 | 0.82 |
| reliability 0.25 | -0.00176 | -0.0022 to -0.0014 | 10/10 | 0.47 | 0.81 | 0.70 | 0.72 |
| deviation 1.5 | -0.00236 | -0.0028 to -0.0019 | 10/10 | 0.62 | 0.86 | 0.86 | 0.78 |
| deviation 2 | -0.00257 | -0.0030 to -0.0021 | 10/10 | 0.67 | 0.88 | 0.86 | 0.82 |
| deviation 3 | -0.00279 | -0.0033 to -0.0022 | 10/10 | 0.71 | 0.90 | 0.91 | 0.84 |
| deviation 4 | -0.00270 | -0.0032 to -0.0021 | 10/10 | 0.71 | 0.90 | 0.91 | 0.84 |
| deviation 6 | -0.00171 | -0.0023 to -0.0010 | 9/10 | 0.71 | 0.90 | 0.86 | 0.84 |
| deviation 8 | -0.00023 | -0.0012 to +0.0011 | 8/10 | 0.73 | 0.91 | 0.89 | 0.86 |
| deviation 3, all weights refitted | -0.00266 | -0.0031 to -0.0021 | 10/10 | 0.71 | 0.89 | 0.86 | 0.82 |
| **deviation 3, anchor 0.9, home edge 85, T 1.1** | **-0.00352** | -0.0041 to -0.0029 | 10/10 | 0.71 | 0.90 | 0.91 | 0.84 |

Findings:

1. **`deviation_scale` is the lever for the lists.** It improves every list measure up to about 4, and the forecast a little, then the forecast degrades. Most of the forecast gain is not from it: see "Where the forecast gain comes from". The committed weights probably under-weight individual differences (the fit's ridge pulls them toward the design's starting values and bounds them at +-2); refitting all 14 weights does not find this, a single multiplier does.
2. **`anchor` below about 0.5 trades the forecast for lists**: a purer player rating (0.25: All-Star share 0.64) forecasts worse than plain team Elo. Near 0.9 it helps the forecast slightly on top of `deviation_scale`; it hurts when combined at 0.75.
3. **`reliability_minutes` hurts every measure**, monotonically. Dropped.
4. Carryover, spread rescale off and a retune change nothing; a margin cap of 15 cuts over-confidence but loses against `deviation_scale`.
5. **Held-out seasons** (2025-26 and partial 2026-27, 1,742 games): committed -0.00188; `deviation 3.5, T` -0.00369; `deviation 3, anchor 0.9, T` -0.00466 (interval -0.0091 to -0.0033). The selection is not an artefact of the report window.
6. **Forecast temperature.** The fit could not find it (tuned on 1981-2014, the miscalibration is after 2014; over-confidence by season runs +0.03 to +0.06 on 2020-25). Swept on the finalist, Brier gap against `elo-mov-1`: T 0.6 -0.00178, 0.7 -0.00342, 0.8 -0.00430, **0.9 -0.00454**, 1.0 -0.00425; on the held-out seasons 0.9 is also best (-0.00582 against -0.00545 at 1.0). T was chosen on the report window only.

## Where the forecast gain comes from

Each piece alone, dBrier against `elo-mov-1`:

| Model | 2015-16…2024-25 | 2025-26…2026-27 |
|---|---|---|
| first fit | -0.00197 | -0.00188 |
| first fit, home edge 85 | -0.00370 | -0.00432 |
| first fit, home edge 85, T 0.9 | -0.00418 | -0.00486 |
| **the committed rule** | **-0.00454** | **-0.00582** |
| the committed rule, home edge 100 | -0.00312 | -0.00371 |
| `elo-mov-1` with a rolling home edge (no players) | -0.00288 | -0.00550 |
| the same, with a back-to-back penalty | -0.00359 | -0.00573 |

The home edge and the temperature are most of the gain. Against team Elo with a rolling home edge the committed rule is better by 0.00166 on 2015-16…2024-25 (interval -0.0026 to -0.0007), and by 0.00032 on the later seasons, where the interval (-0.0017 to +0.0001) includes zero.

**85 is still too high for today's league.** Sweeping only the home edge of the committed rule on 2015-16…2024-25: 85 gives -0.00454, 70 -0.00535, **55 -0.00554**, 40 -0.00509. Home teams won about 60 % of regular-season games through 2018-19 and 54-55 % in most seasons since. Not adopted: it was measured after the rule was chosen.

**The table above mixes two effects.** The search left the home edge at 100 for `deviation_scale` and `reliability_minutes`, and moved it to 85 for every `anchor` row, the final rule included. Those rows gain from the home edge as well as from their rule, so `anchor`'s own effect is not isolated; that a low `anchor` fails stands, since it failed with the advantage.

## What availability could add (the injury question)

The Kaggle files list only who played. The owner has a pre-game active list from the BALLDONTLIE API (free tier). To bound its value without history, the oracle forecasts each game from only the players who actually played (minutes projected as usual). It is an **upper bound**: it also credits coaches' rest, which no pre-game list shows.

| Rating | Normal dBrier vs `elo-mov-1` | Oracle improvement | 95% interval |
|---|---|---|---|
| committed | -0.00197 | -0.00183 | -0.0021 to -0.0016 |
| deviation 3 | -0.00279 | -0.00307 | -0.0033 to -0.0028 |
| deviation 3, anchor 0.9, T 1.1 | -0.00352 | -0.00313 | -0.0034 to -0.0028 |

The sharper the player ratings, the more availability is worth. The forecast already takes a lineup, so an active list is an input change, not a model change.

## The two lists (finalist: deviation 3, anchor 0.9)

**All-time** is built from each player's best five seasons, each in units of its own season's spread (so a 1985 and a 2025 season are comparable), 1981-82 on, 1,000+ minutes a season, 3+ seasons. 92% of its top 50 have 6+ All-Star selections (the best single-season peak: 84%; committed rating: 74%); the 2020s hold 11% of the top 100 and no decade more than 26%. Top 30: LeBron James, Michael Jordan, Giannis Antetokounmpo, Shaquille O'Neal, Nikola Jokic, Tim Duncan, Larry Bird, Magic Johnson, Russell Westbrook, David Robinson, Joel Embiid, Kevin Garnett, Karl Malone, James Harden, Stephen Curry, Luka Doncic, Kevin Durant, Chris Paul, Hakeem Olajuwon, Dirk Nowitzki, Dwyane Wade, Charles Barkley, Kobe Bryant, Kawhi Leonard, Moses Malone, John Stockton, Tracy McGrady, Anthony Davis, Dwight Howard, Clyde Drexler. Players whose careers mostly precede 1981-82 are out of scope (the load starts 1979-80; the first two seasons are burn-in).

**Current** (the end-of-season rating, ending at a player's last game) for 2025-26, unscored: Victor Wembanyama 2385, Nikola Jokic 2336, Shai Gilgeous-Alexander 2276, Luka Doncic 2271, Karl-Anthony Towns 2197, Giannis Antetokounmpo 2136, Jalen Brunson 2110, Kawhi Leonard 2054, LaMelo Ball 1997, Chet Holmgren 1979, Joel Embiid 1975, Isaiah Hartenstein 1963, Cade Cunningham 1938, Jalen Williams 1931, OG Anunoby 1924, Jaylen Brown 1907, Jalen Duren 1901, Stephon Castle 1899, Mitchell Robinson 1896, Jimmy Butler 1893. Role players still sit high (Hartenstein 12th); the stars are no longer buried.

## Open items

1. The home edge should follow the league (a rolling edge, as `team_model.py` has) instead of being one constant; then compare the rules again.
2. The site's all-time tab ranks the raw peak rating, not the career-five list above; serving that list needs a stored era-normalised value.
3. Feed the announced active list into `projected_lineup`; measure it live, since history has none.
4. Calibration after 2014 deserves a real fit. The spread growth is not fixed: the late/early spread ratio (2019-25 against 1990-2005) is 1.09 for the first fit and 1.2 for deviation 3, and 2025-26 is the widest season (250). Era-normalising sidesteps it; its cause is not diagnosed.

## Data notes

- `LeagueSchedule24_25.csv` in the 2026-12-21 download spells its headers `hometeamId,awayteamId` while 25_26 uses `homeTeamId,awayTeamId`; the loader is case-sensitive and loads nothing for the chunk. These runs loaded without the schedule files. A production `SportsDataLoad` of this dataset would hit the same error.
- Ties: the two finals fixed as in migration `d7f3b9e1a5c2`.

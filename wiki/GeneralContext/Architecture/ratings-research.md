---
type: reference
---

# Team and player ratings — research findings

What the 2026-12-18 research found about `elo-mov-1`, the gains left in a team Elo, a player Elo, and loading history back to 1979-80. The build plan is [brief 54](../Prompts/54-ratings-player-elo.md). The human's choices from it become an ADR. Measured numbers name their data. Anything not measured is marked **unverified**.

## How it was measured

- **Team experiments** use FiveThirtyEight's public game file, [`nbaallelo.csv`](https://github.com/fivethirtyeight/data/tree/master/nba-elo) (sha256 `d46ed354…d616bc`). That is the file `scripts/elo_538_check.py` verified `elo-mov-1` against. It holds every NBA score to the 2015 Finals: 42,286 games from 1979-80.
- **Replay and tuning.** Each variant replays from 1979-80 with every team at 1500. 1979-80 and 1980-81 are burn-in. Parameters are tuned on 1981-82…1996-97 and scored on 1997-98…2014-15 (22,597 games), walk-forward. It is the protocol of [0x09c](../../CodeContext/Modules/0x09c-predictions-backtest-results.md) "Sources and wording", moved back in time.
- **Player experiments** need box scores, and the Kaggle dataset was not on this machine. So they ran on a **simulated league with known true skills**:
  - 30 teams, 15-man rosters and 16 seasons;
  - injuries, trades, aging and rookies;
  - 3-minute stints whose margin is the sum of the on-court skills plus noise.

  The simulation tests the method, not the real constants. Real-data numbers come from brief 54's first unit.
- The scripts were scratch work, not committed. Brief 54 rebuilds them as `backend/scripts/` research commands, with tests.

## Finding 1 — `elo-mov-1` is near the ceiling of a team Elo

On 1997-98…2014-15, `elo-mov-1` scores **Brier 0.20649, log loss 0.5990, accuracy 0.6717**. Its calibration is close to exact: the largest gap in any bin is 2.3 points, and most are under 1.5.

| Favourite's p | n | Forecast | Observed |
|---|---|---|---|
| 0.50–0.55 | 3,197 | 0.524 | 0.503 |
| 0.60–0.65 | 3,150 | 0.625 | 0.602 |
| 0.70–0.75 | 2,835 | 0.724 | 0.708 |
| 0.80–0.85 | 2,054 | 0.824 | 0.810 |
| 0.90–1.00 | 751 | 0.923 | 0.913 |

So the overconfidence in production's stored backtest (0x09c: up to 4.2 points per bin over 2005-06…2025-26) is **not built into the formula**. It comes from the seasons since about 2016. Production's own by-season table agrees: Brier is 0.197–0.213 to 2015-16, and 0.211–0.234 after. That era also has the drop in home-win rate the backlog already records. The 538 file stops in 2015, so the fix for the recent era can only be measured on the full Kaggle load (brief 54, unit 1).

Without the margin-of-victory multiplier, the test Brier is worse, 0.20799. The multiplier earns its place.

## Finding 2 — the gains left for a team model are small but real

Each variant is scored on the same 1997-98…2014-15 games. A negative Δ is better.

| Variant | Test Brier | Δ vs `elo-mov-1` | Accuracy |
|---|---|---|---|
| `elo-mov-1` | 0.20649 | — | 0.6717 |
| + back-to-back penalty, 30 Elo (second night of two) | 0.20621 | −0.00028 | 0.6735 |
| + home edge from the rolling home margin (last 2,460 games) | 0.20625 | −0.00024 | 0.6731 |
| Rating on margin, not result (update ∝ actual − expected margin, k 8, win prob from a normal with sd 11) | 0.20610 | −0.00039 | 0.6741 |
| Margin rating + back-to-back 30 + rolling home edge | **0.20555** | **−0.00094** | 0.6740 |

- **The combined gain is not noise.** A season-block bootstrap puts its 95 % interval at −0.0005…−0.0014, and it is better in 14 of 18 test seasons.
- **It is still about 0.5 % of the Brier score.** A team Elo is close to its ceiling.
- **The rolling home edge should matter more after 2019-20**, when home teams' win rate fell (backlog row). That is **unverified** until the full load is replayed.
- **Tuning on the 1980s hurt the test seasons.** The grid's best K, carryover and home edge on 1981-82…1996-97 (K 18, home 110, a 1.04 probability scale) scored *worse* on 1997-98…2014-15 (0.20725) than the untuned 538 constants. The league's parameters drift by era. With history back to 1979, any fitting must use recent training seasons, or let the parameter move over time (the rolling home edge). It must never pool 1979–2026 into one fit.
- **Playoff terms and a probability-scale correction gave nothing** on this data.
- **The biggest structural weakness is roster change**, which no team-only term can see: off-season trades, injuries, rest. Finding 4 addresses it.

## Finding 3 — history before 2003-04 does not change team forecasts

Scoring 2005-06…2014-15, a replay from 1979-80 and a replay from 2003-04 give Brier 0.2069996 and 0.2070005. The mean change in any forecast is 0.00003, and the largest is 0.002. The effect of the starting ratings is gone by the second season (mean |Δp| 0.041 in the first season, then 0.003, then 0.0003).

**So the reason to load 1979-80 onward is player careers, not team accuracy.** The three-point line starts in 1979-80, and Bird, Magic, Jordan, Olajuwon and the rest of the 1980s and 1990s get ratings.

## Finding 4 — a player Elo: what works

**The literature.**
- **The proposed idea is TrueSkill's team model**: start every player at one rating, and make the team's strength the sum of its players' ([Microsoft Research](https://www.microsoft.com/research/project/trueskill-ranking-system/)).
- **Its known weakness is credit.** A game result says how the team did, not who caused it, and the plain sum treats teammates as equal contributors ([arXiv 2106.11397](https://arxiv.org/pdf/2106.11397)). TrueSkill 2 weights players by their individual performance.
- **Basketball's answer is plus-minus regression.** Adjusted plus-minus, regularized as RAPM (Sill, 2010), separates teammates by the margin while each one is on the floor ([arXiv 2601.15000](https://arxiv.org/html/2601.15000)).
- **The commercial metrics (RPM, RAPTOR, EPM) add a box-score prior** to RAPM. Most are proprietary.
- **538 moved from Elo to player ratings.** Its 2019-20 forecast blended RAPTOR player ratings with team Elo, weighted by roster continuity ([538 methodology](https://fivethirtyeight.com/methodology/how-our-nba-predictions-work/)).
- **Player plus-minus exists from 1996-97**, the start of digitized play-by-play ([Sports Reference](https://www.sports-reference.com/blog/2019/08/play-by-play-shot-charts-added-back-to-1996-97/)). Earlier box scores have minutes but no plus-minus.

**The simulation** compares three models on the same games, each scored over 13 seasons and three seeds:

- **team**: `elo-mov-1` by team;
- **result**: player Elo from results only;
- **pm**: result plus a small per-player plus-minus term.

| Model | Brier, actual lineup | Brier, projected lineup | Skill rank correlation (regulars) | Within-team ordering |
|---|---|---|---|---|
| team | 0.2249–0.2275 | same | — | — |
| result (K 12) | 0.2224–0.2250 | 0.2231–0.2259 | 0.48–0.58 | 0.44–0.54 |
| pm (weight 1) | 0.2220–0.2238 | 0.2236–0.2259 | **0.64–0.74** | **0.57–0.70** |
| pm (weight 4) | 0.2266–0.2279 | 0.2252–0.2275 | 0.59–0.66 | 0.54–0.62 |

What it shows:

1. **Player ratings summed into lineups predict games better than team Elo**: about −0.002 to −0.003 Brier, several times the best team tweak. They do it even from results alone, and even with a lineup projected from recent minutes rather than the real one. Injuries, trades and rookies are handled by construction: whoever plays is the team.
2. **Results alone separate players only weakly.** A rank correlation of about 0.5 with true skill means a bench player on a great team is rated above a good player on a bad one. The proposal's intuition, that team strength comes from the players' sum, is right. The credit problem is real.
3. **A small plus-minus term is the biggest single improvement** to the ratings' meaning: rank correlation about +0.15, and within-team ordering +0.13 to +0.16. **Too much plus-minus is worse** (weight 4). Single-game plus-minus is noisy, so its weight must be tuned, not guessed.
4. **Every player since 1979-80 gets a rating, with or without plus-minus.** The result part needs only who played and for how long, and box scores have minutes from 1979-80. Stars carry the most minutes, so team results load onto them, and the games they miss (the Bulls of 1993-95, without Jordan) are evidence too. Plus-minus sharpens a rating; it does not decide who has one.
5. **One method for all seasons, or the all-time list breaks.** A third simulated model used results only for the first half of its history and added plus-minus for the second, as real data would from 1996-97. Its peak ratings spread about 30 % wider once plus-minus starts (sd about 150 → 200), so its all-time top 25 held 0–2 players from the first half. The two models that kept one method throughout drew 11–16 of 25 from it, about what the true skills implied. An all-time ranking across 1979-2026 is fair only if every season is rated the same way. So the rating shown and ranked is results-only, and plus-minus is used only where all compared players have it (brief 54, decision 1).

## The draft player rating, `player-elo-1` (a proposal)

The scale is Elo, the league mean is 1500, and every number is shown as the replay computes it.

- **Team strength in a game** is the minutes-weighted mean of the ratings of the players who played: `T = Σ secᵢ·rᵢ / Σ secᵢ`. In words, a player rated 1700 is one who, with four teammates at his own level, makes a 1700 team. That puts players and teams on one scale.
- **Start.** Every player starts at one fixed rating, `R₀`, the same for all, as the proposal asks. `R₀` is tuned (rookies are below average, so it is likely under 1500). In 1979-80 every player starts at 1500, because who is a veteran is unknown. 1979-80 and 1980-81 are burn-in.
- **Expectation and result** reuse `elo-mov-1`'s formulas on the lineup ratings:
  - the home team's chance is `p = 1 / (1 + 10^(−(T_home + H − T_away)/400))`;
  - the game's change is `D = K · M(margin) · (S − p)`.
- **Each player's change has two parts:**
  - **result part**: `D · 5·secᵢ/Σsec · uᵢ`. A 48-minute player takes the whole `D`, and a 12-minute player a quarter of it. `uᵢ` is an uncertainty multiplier, `1 + b·h/(h + seconds seen)`, so a new player's rating settles quickly and a veteran's moves slowly. This is the provisional-rating idea from chess.
  - **plus-minus part**, from 1996-97 only, and not in the all-time rating (Finding 4, point 5): `k_pm · (pmᵢ − fᵢ·margin − fᵢ·Eᵢ)`, where:
    - `fᵢ` is the share of the game played;
    - `fᵢ·margin` is the team's margin over the player's minutes;
    - `Eᵢ` is the expected lift with the player on the floor, `(0.2·rᵢ + 0.8·others − T) / 28.6` points.

    It credits the player for how much better the team did with him on the floor than his rating already expected.
- **Between seasons** each rating moves toward 1500 (`r ← c·r + (1−c)·1500`, with `c` tuned; the simulation used 0.85). Each season the league's minutes-weighted mean is re-centred on 1500, so "1500" means the league average of that season. A 1985 rating and a 2025 rating are each relative to their own league, and the page says so.
- **Which games count.** Regular season, playoffs, play-in and the Cup final; not preseason or the All-Star Game. Only players with minutes count.
- **Provisional.** A player under a minutes threshold (about 1,000 career minutes; tuned) is shown as provisional, as chess does.
- **Tuning.** `K`, `R₀`, `b`, `h` and `c` are fitted on 1981-82…2004-05, and `k_pm` on 1996-97…2004-05. Everything is scored on 2005-06…2025-26, the same window as `elo-mov-1`'s stored row, so the two compare directly.
- **Acceptance.**
  1. The lineup forecast (ratings + projected minutes) must score no worse than `elo-mov-1` on the held-out seasons.
  2. A named spot-check list of players (MVPs, All-NBA, known role players) is reviewed by the human before any rating is shown.
  3. The ratings must replay deterministically and fit the batch's time budget.

**Not in v1**, each a later version: box-score stats as a prior (they would sharpen the ratings but bring in hand-chosen weights, so the human decides); an injury-report feed for projected lineups; separate offence and defence ratings; position adjustment.

## Loading 1979-80 onward: what must change

- **The floor.** `FIRST_SEASON_START = 2003` (`app/events/dataset.py`) gates the loader, the schedule reader and the `SportsDataLoad` handler. Data from about +28,000 games and +650,000 box-score lines is an estimate from the season counts, **unverified** until a load.
- **Plus-minus before 1996-97.**
  - `PlayerGameStats.plus_minus` is NOT NULL, and `whole_number` raises `DatasetError` on a blank. If the dataset leaves those rows blank, the load fails. If it fills them with 0, the plus-minus records and the player rating both take 0 as real.
  - Either way the column becomes nullable, with null meaning not recorded, before the load. The records library's `plus_minus` list must skip nulls.
  - What the file holds is **unverified**. Steals, blocks and turnovers exist from 1979-80, and minutes per player are **unverified** for the early 1980s.
- **Franchises.**
  - `TEAMS` lists today's 30 franchises by nba.com id. Every 1979-80+ franchise is one of them (Kansas City → Sacramento, San Diego → LA Clippers, Seattle → Oklahoma City, Vancouver → Memphis, New Jersey → Brooklyn); an id outside the 30 raises `UnrecognizedTeamError`, so a load proves it.
  - Charlotte is the trap. nba.com gives the 1988-2002 Hornets' history to today's Charlotte (1610612766), and New Orleans (1610612740) starts in 2002-03.
  - Under `elo-mov-1`'s start rule the 2004-05 Bobcats would inherit the 2001-02 Hornets' rating, and New Orleans would start at 1300 with the Hornets' roster. A team model replayed from 1979 needs a "a season-long gap restarts the franchise" rule and a 2002 relocation mapping. The player rating needs neither.
- **Team names by era.** `teams` holds only today's name, so a 1985 Seattle game would read "Oklahoma City Thunder". The dataset's game rows carry the city and name of each game. Storing them is the human's decision.
- **The published record.**
  - [ADR 0039](../Decisions/0039-our-prediction-disclosure-and-immutability.md) item 3 fixes the historical record's replay at 2003-04.
  - `elo-mov-1` keeps it: `live.py` passes `"2003-04"` explicitly, so its ratings and record do not move when older games are loaded.
  - Any model replayed from 1979-80 is a new version with a new ADR.
- **Records and stats pages** gain 1979-2003. Each record's `since_season` is computed from the data (`records.py` `_window`), so it follows the load. Season pickers and copy that say 2003-04 must be found and changed.

---
type: reference
---

# The rating model search — a plan for many agents and machines

How to search widely for the best team and player rating without fooling ourselves. Read [rating-model-findings](rating-model-findings.md) first: it holds what is already known, and the traps. No search has started, and the human decides the budget and when it runs. It is the "AI that writes the model" of [ADR 0058](../Decisions/0058-fanwire-rating-and-history-from-1979.md) item 8, and it shares its protocol with [brief 44](../Prompts/44-predictions-6-ai-model.md).

## What "best" means

There are three jobs, and one model need not win them all. Score them separately and never blend them into one number.

| Job | Measure | Role |
|---|---|---|
| **Forecast games** | Log loss first, then Brier and calibration, on games not yet seen | Decides the forecast model |
| **Rate players now** | How well ratings before a date predict later results when lineups change (trades, injuries, rest) | Decides the current list |
| **Rate careers** | Stability across eras and agreement between methods | Decides the all-time list, with the human |

Awards (`PlayerAwards.csv`) stay a sanity check, never a target. If a search optimises All-Star share, it learns to imitate voters.

## Rules that do not change

- `elo-mov-1` is never altered. A winner ships as a new version with its own record ([ADR 0039](../Decisions/0039-our-prediction-disclosure-and-immutability.md)).
- Every season is rated by one method (ADR 0058). Data that starts in 1996-97 may be used to **fit** a model, never as a per-game input to the ranked rating.
- Constants are chosen by prediction, then published.
- Nothing goes live without the human.

## Fix these first

Before any scaling, because each would mislead every worker:

1. **Set the baseline to beat**: team Elo with a rolling home edge, a back-to-back penalty and a fitted temperature. Beating only `elo-mov-1` proves little.
2. **Make the home edge follow the league** in the player model, then repeat the `deviation_scale` and `anchor` grid.
3. **Repair the margin-based team model** in `team_model.py`. It scores +0.02 to +0.03, which is a scale fault.
4. **Move the games out of Postgres.** Write one versioned, checksummed file of the replay's input that every machine reads. Workers now each load the database.
5. **Make the replay faster.** One pass over the tuning seasons took about 12 seconds with four running at once, and a tuned configuration about 7 minutes. Reusing the parsed game arrays between passes, or a compiled inner loop, multiplies what every machine can do. It must reproduce the present numbers exactly.
6. **Add a results ledger** (below).

## Seasons: what may be used for what

| Seasons | Use | State |
|---|---|---|
| 1979-80, 1980-81 | Burn-in, never scored | — |
| 1981-82…2014-15 | Fit freely | Used |
| 2015-16…2024-25 | Compare models | Used by 54 configurations; its best score is optimistic |
| 2025-26 to 2026-12-21 | Weak confirmation only | Opened |
| **Games after 2026-12-21** | **The sealed test** | Clean. Open once per finalist |

- **Use rolling origins, not one split**: train to season N−1, score N, for each N from 2005-06. Old seasons mislead about the present, as the home edge showed, so weight recent folds or let parameters drift.
- **Workers never receive sealed games.** The evaluator refuses to score sealed seasons, but it seals whole seasons and cannot split 2026-27. Keep those games out of the workers' data file.
- **Forward testing is the only fully honest test.** Freeze the finalists, then record their forecasts before each game.

## How small a difference can be trusted

- On ten seasons (12,846 games) the interval is about ±0.001 Brier. **Gaps under about 0.0005 cannot be told apart**, so do not rank on them.
- On 1,742 games it is several times wider. One partial season cannot choose between close finalists.
- Trying more models makes the best one look better by luck. Report how many were tried. Choose the simplest model within one interval of the best, and confirm it on data that chose nothing.
- Compare candidates with each other on the same games, not only with the baseline.

## Ideas to search, most promising first

### 1. Learn player credit from who was on the court

The Kaggle folder holds two files nothing here uses yet: `PlayByPlay.parquet` (1996-97 on, 0.9 GB) and `PlayerStatisticsExtended.csv` (1996-97 on; possessions, on-court ratings, usage).

- Rebuild line-ups from play-by-play and fit a regularised adjusted plus-minus (RAPM), which separates team-mates by results while each is on the floor. **Unverified**: whether substitutions are complete enough in every season.
- Then fit the box-score weights to predict RAPM and apply them to every season since 1979-80. This is the approach of Box Plus/Minus, and it respects the one-method rule.
- It attacks the main weakness: credit inside a team, and defence.

### 2. Model uncertainty properly

- A state-space (Kalman) or Bayesian model where each rating carries its own uncertainty, replacing `K`, the uncertainty multiplier, the carryover and `R0` with one mechanism.
- Ageing curves, and starts by age or draft position in place of one `R0`. Check first what the data holds before 1996-97.

### 3. Improve the forecast around the ratings

- Projected minutes from announced availability. The dataset lists only who played, so past gains cannot be measured honestly; collect pre-game lists now, with the time of each.
- Rest, travel, back-to-backs, and margin-based targets.
- A blend of player and team ratings.

### 4. Black-box models, as a ceiling

- Gradient-boosted trees or a tabular model on the same inputs show how much signal is left. If a black box gains little, stop looking for forecast gains and work on the lists. Licences: brief 44.

### 5. Models written by an AI

- An LLM proposes update rules as code and the harness scores them ([fanwire-rating-design](fanwire-rating-design.md) "Later"). This has the most freedom, so the most risk of overfitting. Run it last, with a complexity penalty.

### Not worth repeating

Short-stint shrinkage, `anchor` at 0.5 or below in the present formula, carryover alone, and refitting the 14 weights by the present search.

## Running it on many machines

- **One coordinator, many workers.** The coordinator owns the queue, the ledger and the sealed games. Workers take a configuration and return a result.
- **Split work by configuration, not inside a replay.** A replay is strictly sequential, so a GPU does not help the Elo family. RAPM and black-box models are different: they are matrix work and do parallelise.
- **Size.** A worker uses about 660 MB and one core. Four fitted beside other work on a 6-core, 16 GB machine.
- **Prune early.** Score every candidate on a few recent folds, and give the full folds to the best fifth.
- **Search each family with a method that handles interactions**, such as random or Bayesian optimisation. The present coordinate search does not.
- **Give agents separate families**, and one agent the job of refuting winners: hunting leakage, re-running from scratch, and removing parts one at a time.

### The ledger

One append-only row per run: model family, code commit, data checksum, configuration, seed, folds, every metric with its interval, run time, and whether sealed data was opened. A result that is not in the ledger does not count, failures included.

### Before a result is believed

1. It reproduces from the commit and the data checksum on another machine.
2. A leakage test passes: changing a later game changes no earlier forecast.
3. Removing each part shows what that part adds.
4. It beats the calibrated team baseline, not only `elo-mov-1`.
5. Its calibration is no worse, by season and in the playoffs.
6. For player ratings, the human reads the lists.

## When to stop

- Stop a family when a full round improves its best by less than 0.0005.
- Stop the search when the black-box ceiling is within one interval of the best readable model.
- Set the money and time limit before starting. The human approves any cloud machines or paid model calls.

## Tools that exist

These are in `backend/`; the scripts other than `ratings_fit.py` arrive with PR #394.

| Tool | Does |
|---|---|
| `app/ratings/evaluate.py` | Walk-forward scoring, paired season bootstrap, sealed seasons. Any object with `description` and `walk_forward(games)` can compete |
| `app/ratings/fit.py`, `scripts/ratings_fit.py` | The coordinate search, and writing the constants |
| `app/ratings/team_model.py` | Team Elo variants |
| `scripts/ratings_experiments.py` | Runs a list of configurations, resumable, split across workers |
| `scripts/ratings_oracle.py` | The gain from knowing who played |
| `scripts/ratings_yardstick.py` | The awards check |

The experiment runner starts each configuration from the committed constants, so its "baseline" moves when they change. To repeat an old comparison, set every rule field explicitly.

**The data trap.** In the 2026-12-21 download, `LeagueSchedule24_25.csv` names its columns `hometeamId` and `awayteamId`. The loader is case-sensitive and loads nothing for that chunk. Load from a folder without the schedule files until it is fixed.

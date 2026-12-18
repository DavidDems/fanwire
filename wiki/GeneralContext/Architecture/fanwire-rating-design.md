---
type: reference
---

# The Fanwire rating — design

**A proposal until brief 54's ADR records it.** The design of Fanwire's own team and player power rating, from the findings in [ratings-research](ratings-research.md). The human's answers it follows are those of 2026-12-18 in [brief 54](../Prompts/54-ratings-player-elo.md) "Decisions". The constants are fitted in brief 54's unit 1; none below is final.

## What the rating is

- **Fanwire's own number, not a fact from the box score.** One Elo-scale rating per player and per team: 1500 is the league average of that season, and teams and players share one scale.
- **Only Elo is ranked.** Plus-minus and the box-score stats are shown on the player's profile as facts. Leaderboards and all-time lists rank by the rating alone.
- **Every player since 1979-80 is rated by the same method.** This is what makes Bird, Magic, Jordan and Olajuwon comparable with today's players. Mixing methods across eras breaks an all-time list ([ratings-research](ratings-research.md) Finding 4).
- **"Unbiased" means one rule sets every weight.** Each weight and constant is fitted to predict future games, on seasons the published record does not score, then frozen and published with its fitting window. Nothing is set by hand to favour a style of play.

## The inputs

Game data only, from the Kaggle dataset ([0x02b-events-loading](../../CodeContext/Modules/0x02b-events-loading.md)):

- **The result**: who won, and the margin.
- **Who played, and for how long**: seconds per player.
- **Each player's box-score line**: points, two- and three-point makes and attempts, free throws, offensive and defensive rebounds, assists, steals, blocks, turnovers and fouls. All of these exist from 1979-80.
- **Plus-minus** exists only from 1996-97. It is a **fitting target, never a per-game input**: it helps choose the box-score weights (below), and those weights are then applied to every season alike.

## One game's performance score

For each player in each game, a **performance score** `G` in points per 100 possessions above that season's average:

1. **Era normalization.**
   - Each stat is counted per 100 team possessions, against that season's league average. Possessions are estimated from the team's box score (FGA − OREB + TOV + 0.44 × FTA), which exists from 1979-80.
   - This removes pace and the three-point era's drift: a 1985 rebound and a 2025 rebound are measured against their own leagues.
2. **Box-score value.** `G_box = Σ wₖ × (statₖ per 100 − league averageₖ)`, with fitted weights `wₖ`.
3. **Team anchor.** All of one team's players in the game are shifted by one constant, so the minutes-weighted sum of their `G` equals the team's actual net points per 100 in that game.
   - So the result always counts: a big box-score line in a heavy loss scores lower than the same line in a win.
   - Defence the box score misses is shared by the players on the floor. This is the team adjustment that Box Plus/Minus uses.

## The rating update (Elo)

- **The team's strength in a game** is the minutes-weighted mean of the ratings of the players who played. Injuries, trades and rest need no rule: whoever played is the team. A team's displayed rating is the same mean over its projected rotation.
- **Expected performance.** From the ratings before the game, each player's expected `G` is:
  - his own rating's quality, in points;
  - minus the opponent's minutes-weighted strength;
  - plus his share of the home edge.

  Ratings convert to points at `elo-mov-1`'s 28.6 Elo per point.
- **Update.** `rᵢ ← rᵢ + K × uᵢ × fᵢ × (Gᵢ − expected Gᵢ)`, where:
  - `fᵢ` is the share of the game played;
  - `uᵢ = 1 + b·h/(h + seconds seen)` is the uncertainty multiplier: a new player's rating settles fast, and a veteran's moves slowly.

  Summed over a team, the changes equal actual margin minus expected margin, so the team view stays consistent with the player view.
- **Start.** Every player starts at one rating, `R₀`, the same for all (likely under 1500, since rookies are below average; fitted). In 1979-80 every player starts at 1500. 1979-80 and 1980-81 are burn-in.
- **Between seasons** each rating moves toward 1500 by a fitted share. Then the league's minutes-weighted mean is re-centred on 1500. If the spread drifts by era, each season's spread is rescaled too, and the fitting tells whether it is needed.
- **Provisional.** Below a minutes threshold (fitted; about 1,000 career minutes), a rating is shown as provisional, as in chess.
- **Which games count.** Regular season, play-in, playoffs and the Cup final; not preseason or the All-Star Game.

## Fitting every number

- **The objective is prediction.** One objective sets the weights `wₖ`, `K`, `b`, `h`, `R₀` and the carryover: the log loss of the lineup forecast (ratings + who played) on the training seasons, walk-forward.
- **Plus-minus.** From 1996-97 the fit also asks that `G` agree with each player's on-court plus-minus, with a weight chosen by validation. Ridge regularization keeps every weight near zero unless the data pull it away.
- **Windows.**
  - Fit: 1981-82…2004-05 (plus-minus 1996-97…2004-05).
  - Validate inside the fit.
  - Report 2005-06…2025-26, the same games as `elo-mov-1`'s stored record, so the two compare directly ([ADR 0039](../Decisions/0039-our-prediction-disclosure-and-immutability.md)).
- **Era check.**
  - Per season, the spread of ratings and the share of the all-time top 100 must not jump at 1996-97 or at any rule change.
  - A named spot-check list of players (MVPs, All-NBA, known role players) is reviewed by the human before anything is shown.

## What it gives users

- **Everyone**: team and player power ratings, all-time lists since 1979-80, and a rating history per player.
- **Bettors** need calibrated game probabilities and an honest public record. The live record already exists (ADR 0039).
  - They also want margins and totals. `expected_margin` is hidden in v1 (ADR 0040 item 10), so showing it is a later decision.
  - Showing sportsbook odds beside ours is barred by ADR 0039 item 5, and would need a new ADR.
- **Fantasy players** need per-stat projections. The performance score's parts (scoring, rebounding, playmaking, defence) can become component ratings. Projected minutes come from recent games, and an injury feed comes later.

## Later: an AI that writes the model

The human's long-term aim: an AI that writes statistical models of the data, readable formulas with fitted constants, rather than one opaque function fitted to it. The published method for this is LLM-guided program search:

- **LLM-SR** (ICLR 2025): an LLM proposes equation skeletons from domain knowledge, an optimizer fits their constants to data, and the fit guides the next proposals, as an evolutionary search over programs ([arXiv 2404.18400](https://arxiv.org/html/2404.18400v3)).
- **FunSearch and AlphaEvolve** apply the same loop to whole programs ([arXiv 2510.08317](https://arxiv.org/html/2510.08317v1)).

For Fanwire, a candidate would be the rating's update rule or performance score, written as a Python function. It is scored by the same walk-forward harness, and the winners are kept and shown to the model for the next round.

**What it needs first:**

- **The evaluator.** The walk-forward harness built in brief 54, unit 1 is the evaluator: deterministic, seeded and logged.
- **A sealed test.** A program search tries thousands of models, so it overfits any test set it can see. A final window (for example the last four seasons plus the live record) stays sealed: the search never sees it, and it is opened once per finalist.
- **A complexity penalty**, so the formulas stay readable and publishable.

Each winner ships only as a new model version ([ADR 0039](../Decisions/0039-our-prediction-disclosure-and-immutability.md) item 6). The model's API spend is the human's decision ([work-modes](work-modes.md)). This is [track 44](../Prompts/44-predictions-6-ai-model.md)'s place, now that it has a harness to run against.

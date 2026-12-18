---
type: reference
---

# The Fanwire Rating — design

The design of Fanwire's own team and player power rating, from the findings in [ratings-research](ratings-research.md). The human's decisions are [ADR 0056](../Decisions/0056-fanwire-rating-and-history-from-1979.md), and the build is [brief 54](../Prompts/54-ratings-player-elo.md). The formula itself, which the code units build to, is the module reference [0x0A-ratings](../../CodeContext/Modules/0x0A-ratings.md); this file holds the reasons and the product around it.

## What the rating is

- **Fanwire's own number, not a fact from the box score.** One Elo-scale rating per player and per team: 1500 is the league average of that season, and teams and players share one scale.
- **Only Elo is ranked.** Plus-minus and the box-score stats are shown on the player's profile as facts. Leaderboards and all-time lists rank by the rating alone.
- **Every player since 1979-80 is rated by the same method.** This is what makes Bird, Magic, Jordan and Olajuwon comparable with today's players. Mixing methods across eras breaks an all-time list ([ratings-research](ratings-research.md) Finding 4).
- **"Unbiased" means one rule sets every weight.** Each weight and constant is fitted to predict future games, on seasons the published record does not score, then frozen and published with its fitting window. Nothing is set by hand to favour a style of play.

## How it works, in short

The formula is [0x0A-ratings](../../CodeContext/Modules/0x0A-ratings.md).

- **Each game gives each player a performance score.** It comes from his box-score line, counted per 100 possessions against that season's league average, so pace and the three-point era don't tilt it.
- **The team's score is anchored to its actual margin.** The result always counts, and the defence a box score misses is shared by the players on the floor.
- **The Elo update compares the score with what the ratings expected** against that opponent. A team is the minutes-weighted mean of the players who played, so injuries and trades need no rule.
- **Plus-minus helps fit the weights, never one game.** It exists only from 1996-97, and using it per game would put that era on a different scale.
- **Every constant is fitted** to the walk-forward log loss of the lineup forecast on 1981-82…2004-05, and reported on 2005-06…2025-26, `elo-mov-1`'s own games. The human approves a spot-check list of players before anything is shown.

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

- **The evaluator.** `RATINGS-002`'s walk-forward evaluator is the harness, with sealed seasons built in: deterministic, seeded and logged.
- **A sealed test.** A program search tries thousands of models, so it overfits any test set it can see. A final window (for example the last four seasons plus the live record) stays sealed: the search never sees it, and it is opened once per finalist.
- **A complexity penalty**, so the formulas stay readable and publishable.

Each winner ships only as a new model version ([ADR 0039](../Decisions/0039-our-prediction-disclosure-and-immutability.md) item 6). The model's API spend is the human's decision ([work-modes](work-modes.md)). This is [track 44](../Prompts/44-predictions-6-ai-model.md)'s place, now that it has a harness to run against.

---
type: decision
---

# 0056 - The Fanwire Rating, and game history from 1979-80

Decision: 2026-12-18, the human.

## Context

Teams have an Elo rating (`elo-mov-1`) that drives "Our prediction" and appears in the standings. The human wants a player rating as well, and wants Fanwire marketed as the sports social app with a fair, unbiased statistical power rating of every team and player. In the long run it should draw bettors and fantasy players. The 2026-12-18 research found three things ([ratings-research](../Architecture/ratings-research.md)):

- a team Elo is near its ceiling;
- a player rating summed over lineups predicts games better;
- an all-time list stays fair only if every season is rated by one method.

Player plus-minus exists only from 1996-97, and the data starts at 2003-04.

## Choice

1. **The Fanwire Rating** is the name of Fanwire's own power rating: one Elo-scale number per player and per team, where 1500 is the league average of that season. It is designed in [fanwire-rating-design](../Architecture/fanwire-rating-design.md) and built by [brief 54](../Prompts/54-ratings-player-elo.md).
2. **It is a statistic of Fanwire's, not a fact from the box score.** It is built from game data: the result, who played and for how long, and the box score. Plus-minus may be used to fit it, never as a per-game input, so every season since 1979-80 is rated by one method.
3. **Only the Fanwire Rating is ranked.** Leaderboards and all-time lists rank by it alone. Plus-minus and the box-score stats are shown on a player's profile as facts.
4. **Every weight and constant is fitted to predict future games**, then frozen and published with its fitting window. None is set by hand.
5. **Game history goes back to 1979-80**, the first season of the three-point line, **and is in production before any player rating is built** ([brief 55](../Prompts/55-history-from-1979.md)).
6. **Teams are named as they were in each season.** A 1985 Seattle game reads "Seattle SuperSonics", and old standings use that season's conferences and divisions.
7. **`elo-mov-1` does not change.** It keeps its 2003-04 replay and its record ([ADR 0039](0039-our-prediction-disclosure-and-immutability.md) item 3). A model replayed from 1979-80 is a new version with its own record (item 6).
8. **Later, an AI may write the model**: an LLM-guided search for readable statistical models, scored on the Fanwire Rating's walk-forward harness, with a sealed final test window. Each winner ships only as a new version.

## Consequences

- **Brief 55 changes the data**:
  - `player_game_stats.plus_minus` becomes nullable, with null meaning not recorded;
  - a reference table of franchise eras (name, abbreviation, conference, division by season) is resolved in every game and season response;
  - the loader's floor moves to 1979-80, and the production load follows.
- **Records, leaders and stats pages** gain 1979-80…2002-03. Their "since" season follows the data.
- **Brief 54 builds the rating**:
  - pure computation, the fit on the full history, storage and the batch;
  - the API and pages;
  - then `elo-mov-2` and a lineup model, each shipped only if it beats `elo-mov-1` on held-out seasons.
- **ADR 0039 item 5's methodology page** describes the Fanwire Rating too: what it is built from, its fitted weights and its fitting window.
- **[Track 53](../Prompts/53-ball-knowledge.md)** (Ball Knowledge) gains 1979-2003 players and games once the load lands. Its prompts and rarity must expect them.

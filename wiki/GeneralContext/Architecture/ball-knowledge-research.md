---
type: reference
---

# Ball Knowledge — research findings

What the 2026-12-14 research found about the genre, the data and the design. The choices taken from it are [ADR 0053](../Decisions/0053-ball-knowledge.md), and the build plan is [brief 53](../Prompts/53-ball-knowledge.md). Where a fact below was checked against a source, the source is named. Anything unchecked is marked **unverified**.

## The genre

**Krillion.**
- Seven shared prompts a day, 25 s each, typed answers. Typos and nicknames are matched against a curated list (its FAQ).
- Rarity is not a live player percentage. The FAQ says some prompts score against how often a name appears in written text, and others with LLM help plus manual review.
- Six fixed tiers, from 10 to 100 points, max 700. A wrong answer scores 0. Players often complain about correct answers being rejected.
- Its share card shows tier emojis without the answers. There is an unlimited mode and a paid archive.
- Third-party guides are the source for most of this. Guesses per prompt, streaks and the reset time are unverified.

**Pointless (BBC).** Scored against a 100-person survey taken in advance and never updated. 0 points is best, and a wrong answer scores 100. This proves a fixed, estimated distribution works as a design.

**Immaculate Grid (Sports Reference).**
- Nine guesses; the rarity score sums the % of players who gave each of your answers, plus 100 per empty cell; lower is better. Percentages move during the day.
- There is no defence against looking answers up. The full answer list is shown after play.
- Per-category rules are published: "played for" means appeared in a game, and a team stat must be achieved with that team in one season.
- airball.gg's Hoop Grid treats percentages as meaningful only after 10 players that day.

**Other precedents.**
- NBA.com's Hoop Connect uses fixed rarity tiers worth 10/20/30/40.
- Duolingo's own figures: streak freezes and a lower daily bar improved retention, and friend streaks raised daily completion by 22%.

## Data: what exists

**What is loaded today** (`events/`, [0x02a](../../CodeContext/Modules/0x02a-events-schema.md)):
- The source is the Eoin Moore Kaggle dataset, from 2003-04 only, with the 30 franchises under today's names. The dataset's era team names are read and dropped.
- `Player` carries:
  - the nba.com person id;
  - birth date, height, weight;
  - `country`, which is not reliably the birthplace;
  - `school`, the last stop before the NBA: a college, high school or club;
  - one jersey, a position as G/F/C, and draft year/round/number;
  - first and last season.
- `Player` has no drafting team, birthplace city or per-team jersey.
- `player_season_totals.team_id` is the last team only. "Played for" must come from `player_game_stats`, counting rows with minutes > 0, since dressed-but-did-not-play rows exist.

**The full dataset** (Kaggle metadata, CC0, updated nightly):
- **Box scores since 1947.** Each dated row names the player's team as it was then. 1940s coverage looks partial.
- Distinct players per decade:

  | Decade | Players |
  |---|---|
  | 1950s | 392 |
  | 1960s | 406 |
  | 1970s | 742 |
  | 1980s | 935 |
  | 1990s | 1,075 |
  | 2000s | 1,345 |
  | 2010s | 1,725 |
  | 2020s | 1,495 |

  There are also 3,513 rows with no date and no team.
- **`TeamHistories.csv`**: 140 rows of franchise id, city, name, abbreviation and the seasons active, so relocations and renames are covered.
- **`PlayerAwards.csv`**: by its description, MVP, ROY, DPOY, Sixth Man, MIP, Clutch, All-NBA, All-Defensive, All-Rookie, All-Star, and the Finals, conference-finals and Cup MVPs since 1946-47, with voting from 1996-97. Its columns are uninspected: it is not in the local copy. It has no championships or Hall of Fame.
- **`Players.csv`**: 6,820 rows, with birth date, school, country and draft fields each about 80% filled.

**Wikidata** (CC0; live queries on 2026-12-14):
- **Cross-ids.** 5,541 players have an NBA.com id (P3647), and those values equal Kaggle's person id. Every one also has a Basketball-Reference id (P2685, stored as `j/jamesle01`), and 5,036 have an ESPN id (P3685).
- **Bios are strong.** Birthplace (P19) 5,474; citizenship (P27) 5,531; educated at (P69) 5,080; height 5,240.
- **Team membership is weak.** Only about 22% of the NBA team statements (P54) carry dates, so they can't define stints.
- **Awards are patchy.** Sixth Man has 6 statements; All-NBA covers 67 people; the Hall of Fame 60. Don't use Wikidata for awards.
- **Draft pick numbers are weak.** Only 410 of 3,332 drafted players have one.
- **Popularity.** `wikibase:sitelinks` gives the number of language editions (LeBron James = 115).
- **Access.** Use small queries or the weekly dumps; a large aggregate query timed out. Send a descriptive User-Agent.

**Wikimedia pageviews** (CC0, from 2015-07). The per-article monthly endpoint works: LeBron James had 465,306 views in 2025-11. The enwiki title comes from the Wikidata sitelink.

**A cross-check source.** Sumitro Datta's Kaggle dataset is labelled CC0 and was updated 2026-12-01. It holds awards, All-Star, All-NBA/Defensive/Rookie teams and draft picks with the drafting team, keyed by Basketball-Reference id. Use it only for comparison.

**balldontlie** is the results scraper's source today, under permissive terms. It has no awards, draft-history or franchise-history endpoints.

**Not used.** Basketball-Reference and Stathead (their terms forbid automated access), stats.nba.com, ESPN's undocumented APIs, and Wyatt Walsh's CC BY-SA dataset.

**Gaps with no clean source yet:** jersey numbers by team, trades, coaches. Defer the question families that need them.

## Data: which source feeds which fact

| Fact | Primary | Cross-check |
|---|---|---|
| Stints (player × franchise × era name × season × games) | Kaggle box scores, minutes > 0 | balldontlie (current season) |
| Franchise lineage and era names | Kaggle `TeamHistories.csv` | — |
| Career and season totals | Kaggle box scores (regular season unless the prompt says playoffs) | Sumitro |
| Awards, All-Star, All-League teams | Kaggle `PlayerAwards.csv` | Sumitro |
| Championships | Derived from Finals games; or the 79 champion teams entered by hand, with rosters from box scores | Wikipedia lists |
| Draft year/round/pick | Kaggle `Players.csv` | Sumitro |
| Drafting team | Sumitro or a hand load | Wikidata P647 |
| Birthplace, citizenship, college | Wikidata P19/P27/P69 | Kaggle `country`, `school` |
| Hall of Fame, retired numbers | Hand-made tables, each row checked by a person | — |
| Popularity | Wikimedia pageviews + Wikidata sitelinks + career facts | fanwire's own answer counts |

## Counting rules (one per predicate, versioned, shown as "How we count")

**Teams**
- **Played for**: appeared, with seconds played above 0, in at least one regular-season, Cup, play-in or playoff game for that franchise. Preseason, All-Star, DNP and roster-only stints don't count. Ten-day and two-way appearances do.
- **Franchises with their history, named in the prompt.** For example: "Thunder (incl. Seattle SuperSonics 1967–2008)". Charlotte is the exception: since 2014 the NBA assigns the 1988–2002 Hornets to Charlotte, and New Orleans starts in 2002.
- **ABA** years don't count unless the prompt says so. BAA years count as NBA.

**Draft, origin and school**
- **Drafted by**: the team that made the pick. Kobe Bryant was drafted by Charlotte.
- **Born in** and **citizen of** are separate predicates; there is never a vague "from". US territories are listed as themselves (Tim Duncan: US Virgin Islands).
- **Played college basketball at**: appeared for that school in at least one NCAA season. Until a cross-checked source exists, only "last school before the NBA (per NBA.com)", labelled exactly so.

**Stats and awards**
- **A stat with a team**: achieved with that team in one season. Split-season totals count for neither team.
- **Awards**: official winners; co-winners all count. Verify each co-winner against a second source before it becomes a fixture.

**Every pool**
- Each pool states its cut-off ("through games of Dec 13, 2026") and is frozen at publish.
- A stint whose evidence touches a known-missing box score is flagged for review.

## Question families

There are about 50 families. The ones with the strongest data come first:
- **Teams and stints:** two teams, three teams (the boss prompt), team in a decade, N+ franchises, a whole career with one team, teammates in the same season.
- **Draft:** drafted by a team in a decade, No. N overall pick, undrafted players who became All-Stars, long-career second-rounders.
- **Origin and school:** born in a country or state, last school.
- **Awards:** an award, an award with a team, All-Star with a team, exactly one All-Star selection, All-Defensive but never an All-Star, champion with a team, titles with two franchises.
- **Stats:** a season stat threshold with a team, two-stat seasons, career thresholds, single-season threes.
- **Physical and career:** height bands, 15+ seasons.
- **Non-player answers, for variety:** franchises, seasons, colleges, countries, arenas and coaches, the last two once sourced.

**Deferred** until a verified source exists: jersey numbers, trades, coaches, family ties.

A family's typical answer-set size ranges from about 5 (an award with a team) to 400 (born in a big state). Filters ([ADR 0053](../Decisions/0053-ball-knowledge.md) item 15) keep a daily to 12–300 answers. Families with tiny sets suit endless mode or the boss slot.

## Rarity and scoring

**Popularity score per player.** A weighted sum of transformed features, with hand-set starting weights fitted later on real answers:

| Feature | Transform | Starting weight |
|---|---|---|
| 12-month enwiki pageviews | log | 0.35 |
| Language editions | log | 0.20 |
| All-Star picks | sqrt | 0.15 |
| Awards | weighted sum, log1p | 0.10 |
| Recency, `exp(−seasons_since_last/12)` | — | 0.10 |
| Career minutes | log | 0.10 |

**The prior for a prompt.** Add a prompt-fit term, such as the share of a career spent with the prompt's teams. Take a softmax over the valid answers with temperature about 0.5. That gives each answer's prior share.

**The blend with real answers.** `p = (k·prior + count)/(k + N)`, with k = 50 at first. Later, k and the temperature are fitted weekly on held-out answers. When a player's own score is computed, their own answer is left out of the counts.

**Score.** C is the share of expected answers more common than yours, plus half your own share. Points are `10 + 90·C^0.7`.
- Worked example: three answers at 30/20/12% plus a 40-answer tail score 34, 57 and 70; a 4.6% answer scores 76, a 1.9% answer 91, and 0.5% or rarer about 100.
- Simple `100·(1−share)` fails to separate answers on prompts with hundreds of valid players, and a log score needs a cap. That is why the percentile form was chosen.

## Answer entry and integrity

**Entry is a search-and-pick list, graded by player id.**
- The search key is lowercase, with accents and punctuation removed, built in Python at load time and indexed with `pg_trgm`.
- An alias table holds renamed players, e.g. Ron Artest / Metta World Peace / Metta Sandiford-Artest, Enes Kanter Freedom, Lew Alcindor.
- Results rank by name match, then popularity. Same-name players are told apart by years, position and birth year.
- About 200 tests check that each expected player is in the top 8.

**Grading and limits.**
- The server grades. The full answer list is shown only after the attempt closes.
- One attempt per account per prompt is a database constraint.
- The search is rate-limited and takes no prompt id.
- A spike in identical answers raises an alert.

**Known-fact fixtures**, run after every load:
- Vince Carter played for 8 franchises.
- The 2003 draft: LeBron James at #1, Darko Miličić at #2.
- Kobe Bryant was drafted by Charlotte. Dirk Nowitzki by Milwaukee. Luka Dončić by Atlanta.
- Joel Embiid was born in Cameroon. Tim Duncan in the US Virgin Islands.
- One roster-only player and one DNP-only player must be excluded.
- A 2005 Seattle appearance resolves to the Thunder franchise.
- A 1999 Hornets appearance resolves to Charlotte; a 2005 one to New Orleans.
- Retired players' career counts never shrink between loads.

## Endless mode

- **Repeats:** a player sees no prompt again within 180 days. Families seen recently are down-weighted, and a bandit weights families by engagement, with a floor so none disappears.
- **Ratings:** Elo with a Glicko-style uncertainty for players and prompts, scored with partial credit (points/100), aimed at an expected outcome of 0.55–0.75.
- **Separation from the daily:** daily prompts never appear in endless before their date. Endless answers never feed daily rarity.

---
type: decision
---

# 0053 - Ball Knowledge: a daily basketball rarity game

Decision: 2026-12-14. The human (items 1–9) accepted the Director's recommendations on items 1–4 as their answers and gave items 5–9 directly. Items 10–18 are Director defaults taken from the research, open to change by the human. Extends [ADR 0032](0032-product-scope-nba-discussion-app.md)'s scope and amends [ADR 0017](0017-navigation-and-home-rail.md)'s phone bar; every other item of theirs stands.

## Context

Predictions give a reason to visit on game days, but posting is rare while users are few. The human wants a second daily habit: **Ball Knowledge**, a basketball trivia game in the style of the rarity genre. A prompt such as "Name a player who played for both the Spurs and the Knicks" is answered with one name, and rarer correct answers score more. There is a shared daily set and an endless training mode.

On 2026-12-14 five research passes covered:
- the genre's games and their scoring;
- data sources;
- question-bank design and rarity scoring;
- answer correctness and input;
- the codebase's fit.

Their findings are in [ball-knowledge-research](../Architecture/ball-knowledge-research.md). Two findings shape this record:
- The live database holds box scores only from 2003-04, with relocated franchises under today's names. An all-history prompt would silently mark earlier players wrong.
- Rarity games score against an estimate before they score against live crowds. Pointless uses a fixed 100-person survey. Krillion's FAQ describes text-frequency data, LLM help and manual review. A small app can therefore score fairly from day one.

## Choice

**The human's answers**

1. **Full history.** Ball Knowledge loads the whole Eoin Moore Kaggle dataset, with box scores back to 1947, team histories and awards. It goes into the game's own tables, keyed by the nba.com person id, with each era's team names kept. The `events/` and `predictions/` tables and their 2003-04 start are unchanged. Prompts use only seasons whose box scores phase 1 confirms complete; any earlier season is named in the prompt's era.
2. **The daily set**:
   - Five prompts, easy to hard, one guess each, 30 seconds each.
   - The server enforces the timer against its own clock.
   - A wrong answer or a timeout scores 0, never negative.
3. **Guests play.**
   - A guest's attempt and streak live only in their browser, since business rule "no data write for unregistered users" stands.
   - Signing in saves attempts and the streak from then on.
   - Guest answers never count toward rarity.
4. **Its own streak**, separate from predictions. A missed day breaks it unless a freeze covers it: one freeze is earned per week, and at most two are held.
5. **Navigation (amends ADR 0017).**
   - On phones, Sign out leaves the bottom bar and becomes the last item of the avatar's account menu (after Profile, History, Account settings).
   - From 40em it stays the sidebar's last item.
   - Ball Knowledge takes the freed bar slot, after Rankings.
   - A restored session with no active profile has no account menu, so on phones it keeps a header Sign out (Director default, so such a visitor still has a way out).
6. **Prompt wording.**
   - The human reads every daily set before it is published, so nothing sounds odd.
   - Phrasing help is optional, and chosen for each bank build: a cheap hand-run agent on the subscription, or a narrow Haiku API helper call.
   - Neither ever writes, extends or grades an answer key.
   - The product calls no LLM at runtime.
7. **Popularity data** comes only from free, legal sources. Wikipedia pageviews are the main benchmark. The number of Wikipedia language editions and career facts (games, minutes, All-Star picks, awards) supplement them. No source is scraped against its terms.
8. **Same data, same posture.** The feature uses the app's existing data sources and adds no data-use concern of its own. Marketing presents features only and never names a team, a player or the league; it uses dummy teams. The planned move of all sports data to the balldontlie API, before the site earns money, covers this feature too.
9. **Search rule amended.** A player-name search box is allowed for answer entry, alongside the Stats tab's existing player search. Business rules carry a Ball Knowledge section.

**Director defaults (from the research; the human may change any)**

10. **Answer entry** is pick-from-search over every player in the knowledge base, not free text.
    - The search takes no prompt id and never ranks by validity. A result shows years active, position and birth year, never teams.
    - Search is accent- and punctuation-insensitive (`pg_trgm`), with a hand-checked alias table for renamed players.
    - It is rate-limited.
11. **Rarity.**
    - Each valid answer gets an estimated share p: the chance a fan names it. Before play, p is a softmax over a popularity score (item 7) and a prompt-fit term.
    - Then `p = (k·prior + count) / (k + N)`, with k = 50 to start. Only signed-in accounts at least 7 days old with a verified email are counted; guest and endless answers never are.
12. **Scoring.**
    - C is the share of expected answers more common than yours, plus half your own share.
    - A correct answer scores `10 + 90·C^0.7` points, from 10 to 100, whatever the prompt's answer count.
    - An answer nobody else gave earns a +20 bonus, only when at least 20 counted accounts answered and its estimated share is at most 2%.
    - The score is shown as one of six tiers with fanwire's own names. A crowd percentage appears only once 10 counted accounts have answered.
    - The day's points are provisional and freeze at the reset.
    - Points are non-monetary, as in predictions.
13. **The day** is the US Eastern date, the same as predictions, and resets at 00:00 Eastern.
    - Daily sets are chosen days ahead from the bank, reviewed (item 6) and frozen.
    - A set is served once its date arrives, so no publish job is needed. Only the score freeze is a scheduled job.
14. **Correctness.**
    - Every kind of prompt has one written, versioned counting rule, shown under the prompt as "How we count". For example, "played for" means appeared in at least one game; being on the roster doesn't count.
    - Every answer key is built from two sources where two exist. A disagreement blocks publishing until the human resolves it.
    - Tests with known facts run after every load.
    - The key, its rule version, data date and prior are snapshotted at publish.
    - A dispute button feeds a review queue. A fix is a new key version that regrades everyone: an added answer scores, a removed answer keeps its points, and a streak broken by our error is restored.
15. **Prompt selection filters**:
    - 12–300 valid answers.
    - No answer above 30% of expected picks, and the top three together at most 55%.
    - At least five deep cuts and two easy answers.
    - No family twice in a day.
    - Cool-downs: 4 days for a family, 3 for a team, 7 for an award, 180 for a team pair.
16. **Endless mode** has three lives and an Elo-style rating for each player and each prompt, aimed at about a 65% success rate.
    - A prompt doesn't repeat for a player within 180 days.
    - A daily prompt never appears in endless before its date.
17. **Social, not global.** The result screen shows the player's percentile among everyone's daily scores and how the people they follow did. There is no global leaderboard and no notification type in v1.
18. **A new backend module, `trivia/`**, built like `predictions/`:
    - its own on/off switch that answers 404 when off;
    - bigint identity keys;
    - no reads of `events/` tables, because it owns its knowledge base;
    - an account-deletion remover.

## Consequences

- **Scope.** The app is no longer only a discussion app: Ball Knowledge is a second daily game beside predictions. `business-rules.md` gains its section, and its search rule now allows answer entry (item 9).
- **The track.** The work runs as the Ball Knowledge track, [brief 53](../Prompts/53-ball-knowledge.md), in phases:
  1. the knowledge base;
  2. the bank builder;
  3. the game API;
  4. the page and the nav change;
  5. endless mode;
  6. disputes and tuning.
  Phases 1–4 are a daily launch. Every phase is `hand` work in `TODO/02-backlog.md` "Ball Knowledge".
- **Cost.** Postgres and Lambda only, plus one scheduled freeze job. The bank build runs offline at first. Popularity pulls (Wikimedia pageviews, Wikidata) are free and offline. Any Haiku phrasing call is a narrow helper call priced before use (item 6).
- **Wikidata (CC0)** joins on the nba.com person id and supplies birthplace, citizenship, education and cross-ids. Its team-membership dates are too sparse to define stints, so box scores define stints.
- **The ADR 0017 phone bar** gives up Sign out; `layout.md` §1 is updated by the unit that builds it.

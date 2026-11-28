---
type: decision
---

# 0047 - A second data source for the current season's final scores

Decision: 2026-11-19, the human, answering the results-scraper research
(`Prompts/38`). Recorded 2026-11-28 as the scraper track's first deliverable.
Amends [ADR 0032](0032-product-scope-nba-discussion-app.md)'s "one
sports-data source".

## Context

The daily Kaggle refresh (`EVENTS-008`) brings a game's result 24 to 48 hours
after it is played. Predictions ([ADR 0037](0037-predictions-module-and-batch-lambda.md))
settle picks from stored results, so a pick made tonight would settle two days
later. A same-night source for final scores fixes that. Box scores can keep
coming from Kaggle.

## Choice

1. **balldontlie's API, free tier, for the current season's final scores
   only.** It gives final scores and a Final status, not box scores. The paid
   ALL-STAR tier ($9.99 a month) is a phase 2, only if the human wants
   same-night box scores.
2. **No live scores, ever.** A game is written only once the source reports it
   final (`status_state` is `final`).
3. **Legal basis.** Results are facts, free to record in Canada and the U.S.;
   only how they are acquired carries risk. balldontlie's terms (re-read
   2026-11-27, dated 2026-10-20) allow storing, displaying and commercial use
   with no attribution. They forbid sharing the key, evading the rate limit,
   building a substitute feed, and calling the data official league data.
4. **Ownership.** Kaggle keeps every past season and the current season's box
   scores. The scraper writes the current season's final scores. The Kaggle
   schedule file gives tip-off times and nba.com game ids, and the daily
   refresh runs unchanged.
5. **It runs on the human's Windows PC**, not in AWS. Sweeps run every 30
   minutes, ET: weekdays 21:30–02:00 and weekends 15:00–02:00, with a re-check
   at 10:00 of the previous day's games. It signs in through a new IAM Identity
   Center permission set, `FanwireResultsScraper`, that the human creates. No
   long-lived keys.
6. **Two writers, kept apart.** The scraper writes its own prefix,
   `nba-scraper/`. `SportsDataLoad` gains an optional event key
   `"source": "scraper"` from a fixed allowlist; without it, the load behaves
   exactly as before. A changed score is a `GameConflict` and is alarmed. The
   first writer's score stands until the human decides.
7. **Proven before it loads.** Over 14 game days and at least 100 games in
   shadow mode: zero mismatches with Kaggle on game id, teams and final score,
   and every game written within two sweeps of turning final. A failure
   restarts the count.

## Consequences

- Code lives in `backend/app/results/`, with CLIs in `backend/scripts/`. It
  reads `app.events` only through `app.events.dataset` and the refresh's
  check, never the `events` models (the connection rule).
- `index.md`'s "one sports-data source" line under "Explicitly out of scope"
  changes when the scraper goes live.
- The units are `EVENTS-018` to `EVENTS-022` and `INFRA-010`.
- Phase 2's box scores need a person map and in-place corrections by the
  loader. That needs a new update of `Prompts/38` when the human asks.

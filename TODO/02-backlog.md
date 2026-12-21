---
type: reference
---

# 02 — What is left to build

Open build work only, in one list. Nothing is planned outside this file.

**Mode:** every item has one, chosen by
`wiki/GeneralContext/Architecture/work-modes.md` "Choosing a mode for a
backlog item":

- **`hand`**: code, run by the human on the subscription against a spec on `agent/<ID>`.
- **`auto`**: the orchestrator on metered API credit, only when the human says so.
- **`director`**: `.ai/`, `.github/`, `wiki/GeneralContext/` or `AGENTS.md`, or a human decision first.

**Task** is the task id once a spec exists (`.ai/tasks/<ID>/`), and `—` until
then. Writing a spec is Director work. When an item is done, delete it here
and record the result as current-state fact in the module file it changed.

**Order of work:** the Outstanding-work tracks are finished
([ADR 0035](../wiki/GeneralContext/Decisions/0035-outstanding-work-answers.md)). What is left runs in
`wiki/GeneralContext/Prompts/29-outstanding-work.md`: the predictions tracks
left. Each row below names its track.

## Agent system

Findings, evidence and the agreed plan are `.ai/docs/handoff.md` §10; what is
proven live is `.ai/docs/handoff-live-proof.md`. Every `director` item is one
PR, with its structural assertion in `.ai/tests/test_workflows.py` where it
changes a workflow.

14. **Parked for API cost** ([ADR 0035](../wiki/GeneralContext/Decisions/0035-outstanding-work-answers.md)):
    proving the cheap automations' two fixes live (`Prompts/04`), exercising a
    failure path on purpose (`handoff.md` §6, item 3), and whether
    `--permission-mode acceptEdits` suits a worker that runs a tool (from the
    worker-shell brief, retired by [ADR 0046](../wiki/GeneralContext/Decisions/0046-scraper-and-predictions-readiness.md)).
    Each needs metered runs; the human revisits only by choosing to spend.

Decided, nothing to build: bot-opened PRs keep `action_required`.

## Improvement roadmap

From the Director's review of 2026-10-19. Its last briefs, `12`–`15` (evals,
the worker shell, the learning loop, the context graph), each needed metered
API runs and were retired on 2026-11-27
([ADR 0046](../wiki/GeneralContext/Decisions/0046-scraper-and-predictions-readiness.md));
reviving one takes a new brief.

| Item | Mode | Task | Next delivery |
|---|---|---|---|
| [Production security, cost and test effectiveness](../wiki/GeneralContext/Prompts/50-production-review.md) | director | TRACK50-007 through TRACK50-013 | Parked for feature development. The Low patch is on main and deployed. The advisory publication decision and spend review remain pending. [ADR 0051](../wiki/GeneralContext/Decisions/0051-track50-completion-and-overnight-authority.md) preserves 008 best-effort, 009 attribution unknowns and 011 trusted authority. Revisit the 007/010 alarm and diagnostic gaps when feasible under the budget and privacy constraints. [Audit](../wiki/GeneralContext/Architecture/production-security-cost-review.md) preserves evidence, approximate post/report/upload limits and open tooling triage. |

## Workflow ideas, not yet designed

From the human's whiteboard (2026-10-17). Each needs a design discussion
before a brief.

| Item | Mode | Notes |
|---|---|---|
| **A pipeline diagram, explained as a slide** | `director` | Once off. A slide deck artifact, not repository content. Ask a Director session for it when wanted |

## Sports data

NBA data from the Eoin Moore Kaggle dataset, 2003-04 onward (the human's
choice, 2026-10-13; `EVENTS-001`, fanwire-archive#139, loaded a first, thinner dataset).
The dataset's facts and the human's data decisions are `Prompts/06-nba-data.md`.

| Item | Mode | Task | Where it came from | Notes |
|---|---|---|---|---|

The results scraper (track 38) is live since 2026-12-02; how it
runs is `wiki/CodeContext/Modules/0x02f-events-results-operations.md`.

## Predictions

Users pick NBA winners, earn non-monetary points and are ranked; every game
shows "Our prediction" ([ADR 0037](../wiki/GeneralContext/Decisions/0037-predictions-module-and-batch-lambda.md)–[0040](../wiki/GeneralContext/Decisions/0040-predictions-track-answers.md); 0040 holds the human's answers).
Runs UI first ([ADR 0049](../wiki/GeneralContext/Decisions/0049-predictions-ui-first.md)):
39, then 42 and 43 with the launch, then 40 (the batch), then 41.
One row per track; its brief lists the units.

| Item | Mode | Task | Where it came from | Notes |
|---|---|---|---|---|
| **`elo-mov-1` in the playoffs**: full-load Brier 0.2201 against the regular season's 0.2129, only 0.0155 under the playoffs' home-win baseline (regular: 0.0308); accuracy 0.6517 against 0.6613 (`0x09c` "The full local load") | `hand` | — | ADR 0040 item 11, 2026-12-04 | Never a change to `elo-mov-1`: a playoff term is `elo-mov-2` or track 44, fitted on 2005-06–2014-15 only |
| **`elo-mov-1`'s home edge since 2019-20**: home teams won 0.545–0.581 of games in 2019-20…2025-26 (0.576–0.613 before) while `H` stays 100; 2020-21 is the worst season (accuracy 0.608, Brier 0.2336), 2022-23 next (0.2307) (`0x09c` "The full local load") | `hand` | — | ADR 0040 item 11, 2026-12-04 | May share a cause with the overconfidence row; a smaller or time-varying `H` is `elo-mov-2` or track 44, never `elo-mov-1` |
| **`elo-mov-1`'s expected margin**: MAE 10.06 overall, rising from 8.9–9.7 (2005-06…2015-16) to 10.0–11.6 after (`0x09c` "The full local load"). Ad hoc from the same replay: it overstates the home margin by 0.87 points (1.33 since 2016-17), and a constant at the games' own mean home margin scores 11.15 | `hand` | — | ADR 0040 item 11, 2026-12-04 | Not shown in v1 (ADR 0040 item 10), so nothing reads it yet; a divisor or home-edge change is `elo-mov-2`, before any page shows a margin |
| **`elo-mov-1` is overconfident**: in its stored backtest (27,061 games) the favourite wins 0.4–4.2 points less often than forecast in every calibration bin, largest at 0.65–0.75 and 0.80–0.85 (`0x09c`) | `hand` | — | ADR 0040 item 11, 2026-12-04 | Never a change to `elo-mov-1` (ADR 0039): a candidate fix (e.g. a smaller K or a shrunk home edge, fitted on burn-in seasons only) is `elo-mov-2`, through track 44's comparison or its own ADR |
| **Serve empty calibration bins as null**: `CalibrationBinOut.mean_forecast`/`observed` are non-nullable, so `GET /predictions/model` serves an empty bin's means as 0.0 (the page shows "–" for n = 0) | `hand` | — | PREDICTIONS-010 (#274), Director default | Backend schema + `openapi.json` + FRONTEND-061's generated types and `ModelRecordPage` in one unit |
| **Predictions track 44**: a machine-learning model compared with Elo (TabPFN, LightGBM, a Bayesian/Kalman rating model) | `hand` | — | ADR 0039 item 6 | **Parked** by the human; 41 is finished, and the `elo-mov-1` weakness rows above are candidates to beat. `Prompts/44-predictions-6-ai-model.md` |
| **Fanwire Rating, track 57**: Fanwire's own power rating for every player and team since 1979-80, from game data only, every weight fitted and published; then `elo-mov-2` and `lineup-elo-1`, each shipped only if it beats `elo-mov-1` ([ADR 0058](../wiki/GeneralContext/Decisions/0058-fanwire-rating-and-history-from-1979.md)) | `hand` | RATINGS-001…004, EVENTS-028, FRONTEND-083 built on PR #392 (2026-12-21, awaiting the fit and review); RATINGS-002's fit and PREDICTIONS-013…014 remain | The human, 2026-12-18 | [`Prompts/57-fanwire-rating.md`](../wiki/GeneralContext/Prompts/57-fanwire-rating.md). Covers the `elo-mov-1` weakness rows above as `elo-mov-2` candidates |
| **Team search finds former team names**: the Stats tab's team search also matches a franchise's earlier names (Seattle SuperSonics, New Jersey Nets, Charlotte Bobcats, Vancouver Grizzlies) and opens that franchise; it matches only today's 30 names now. Needs the eras on `GET /events/teams` (or a sibling read) and a frontend unit | `hand` | — | The human, 2026-12-20 | Found by `FRONTEND-082`'s browser check; a spec and its Director PR first. The era table is `team_eras` ([0x02a](../wiki/CodeContext/Modules/0x02a-events-schema.md)) |

## Home feed

A seeded weighted-random home feed in place of follows-only ([ADR 0056](../wiki/GeneralContext/Decisions/0056-weighted-random-feed.md)); the brief is [`Prompts/54-weighted-random-feed.md`](../wiki/GeneralContext/Prompts/54-weighted-random-feed.md).

| Item | Mode | Task | Where it came from | Notes |
|---|---|---|---|---|
| **Home feed**: the sequence (pool, weights, 2/3 slot pattern, cursor, caps and reset on a follow change) and its frontend (cursor paging, end card, scroll loading, reset on follow) | `director` (spec), then `hand` | — | ADR 0056; the human's empty-feed bug report, 2026-12-18 | Two hand units on a shared contract; a tuning pass and `aws-cost-latency-review` after they are live |

## Ball Knowledge

A daily basketball rarity game beside predictions ([ADR 0053](../wiki/GeneralContext/Decisions/0053-ball-knowledge.md)).
The track's brief is [`Prompts/53-ball-knowledge.md`](../wiki/GeneralContext/Prompts/53-ball-knowledge.md); phases 1–4 are the daily launch.

| Item | Mode | Task | Where it came from | Notes |
|---|---|---|---|---|
| **Phase 1, knowledge base**: the `trivia/` module (switch off) and the full-history load (stints, franchise eras, players, awards), Wikidata enrichment, popularity | `hand` | — | ADR 0053 items 1, 7, 18 | Download the current dataset first (`PlayerAwards.csv`); known-fact fixtures from the research doc |
| **Phase 2, bank builder**: versioned predicates with "How we count" text, ~12 families, filters, prior, two-source comparison, review CLI | `hand` | — | ADR 0053 items 6, 11, 14, 15 | The human reviews every daily set; an optional phrasing helper, chosen per build |
| **Phase 3, game API**: player search (`pg_trgm`, aliases), daily, timed answers and grading, results, streaks, the 00:00 Eastern score freeze | `hand` | — | ADR 0053 items 2–4, 10–13, 17 | One new scheduled job (Rule → Lambda) |
| **Sign out into the avatar menu on phones**: off the bottom bar, last in the account menu; the sidebar keeps it last from 40em | `hand` | — | ADR 0053 item 5 | A small frontend unit before the page; a profile-less session keeps a header Sign out on phones |
| **Phase 4, the page**: daily flow, timer, reveal, share card, guest play in local storage, nav slot; then the launch switch | `hand` | — | ADR 0053 items 2, 3, 5 | Follows ADR 0050; launch after the human approves |
| **Phase 5, endless mode**: lives, player and prompt ratings, seen-history | `hand` | — | ADR 0053 item 16 | After the daily launch |
| **Phase 6, disputes and tuning**: dispute button, corrections log and regrade; fit the blend's k and temperature; more families | `hand` | — | ADR 0053 item 14 | After real answers exist |

## Backend and infra

| Item | Mode | Task | Where it came from | Notes |
|---|---|---|---|---|
| **Break the posts → predictions import cycle**: `posts.models` → `data_link` → `predictions.service` → `users.service` → `media.models` → `posts.models`; `data_link.py` imports `predictions.service` at call time to avoid it | `hand` | — | POSTS-011 review (#219) | A small refactor of `users/` or `media/` imports, then a top-level import |
| **Give a shared pick's preview its lock time**: `PickPreviewView` has no `lock_at`, so an open pick's card shows no "Locks…"/"Locked" word | `hand` | — | FRONTEND-068 (#226), Director default | Backend field + the card's state word |
| **Name the game in a lone-void picks_settled notification**: the row reads "Your pick was not counted: the game was postponed." because no read gives `void_nba_game_id`'s teams (ADR 0040 item 7 wants "for BOS–MIA") | `hand` | — | FRONTEND-068 (#226), Director default | Expose the teams on the notification, or a cheap game read |
| **Index `team_ratings(model_id, season)`**: the Seasons table's Elo read (`predictions/ratings.py`) filters on both columns; check whether an existing index already covers it | `hand` | — | Track 51 close, the human's choice, 2026-12-12 | One Alembic migration if none does; compare the query plans before and after |
| **Make CI test the dependencies a deploy would install**: the backend's dependencies are unpinned ranges with no lockfile, `backend-test` reuses a cached `pip install` layer, and the Lambda image installs fresh, so a new transitive release reaches production untested (opentelemetry-api 1.46.0 failed every request on 2026-12-04; only `perf-advisory` built fresh) | `director` | — | perf-advisory on #282, Director | A lockfile or constraints file that CI and the image share, or a scheduled fresh-build run |

## Dropped: new-device security

`AUTH-002` and `AUTH-003` are dropped ([ADR 0035](../wiki/GeneralContext/Decisions/0035-outstanding-work-answers.md)): a challenge that withholds tokens needs an email path (SES, email MFA, a paid plan) the project rules out. Their task directories stay until a task branch removes them.

## Frontend

| Item | Mode | Task | Where it came from | Notes |
|---|---|---|---|---|
| **F23, the cold first load**: the home page's first load took 7.6 s against the 2.5 s largest-paint target (UI review F23); the cause is unknown. Specified by [ADR 0057](../wiki/GeneralContext/Decisions/0057-cold-start-load-order.md) and [`Prompts/55-cold-start-load.md`](../wiki/GeneralContext/Prompts/55-cold-start-load.md): a fixed load order, a text-only first feed response, loading visuals, skeleton pages | `director` (diagnosis), then `hand` | — | [ADR 0052](../wiki/GeneralContext/Decisions/0052-ui-review-verdicts.md) item 4; moved here by the human when track 51 closed, 2026-12-12 | A read-only diagnosis from existing telemetry first, then a unit within [ADR 0051](../wiki/GeneralContext/Decisions/0051-track50-completion-and-overnight-authority.md) item 4 (no added AWS spend); if only a paid fix works, document the gap and the owner's options |
| **Rank Search's players**: `GET /events/players?q=curry` lists Eddy and JamesOn Curry before Stephen, so Search's three-player preview (`FRONTEND-079`) can miss the player people look for | `hand` | — | Track 51 close, the human's choice, 2026-12-12 | Rank recent and active players first in the backend search; the Stats tab's list takes the same order |
| **Frontend duplicates from track 51**: two made-attempted formatters (the en dash used on the game and player pages, and `lib/format.ts`'s hyphen version, whose game-page callers are gone); two player fetchers of one shape (`api/stats.ts` `playerDetailQuery`, `features/players` `playerQuery`; they share a cache key, so it is safe today); `schedule/days.ts`'s own `easternToday` | `hand` | — | Track 51 close, the human's choice, 2026-12-12 | One unit, `zero-tech-debt`; no visible change |
| **Notifications read state and an unread badge**: a `read_at` column, mark-read on open, an unread count, the badge on the header icon | `hand` | — | ADR 0048 item 4 | Not in v1. Needs a backend unit, then the badge on `FRONTEND-065`'s header icon |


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
`wiki/GeneralContext/Prompts/29-outstanding-work.md`: the results scraper, then
the predictions tracks. Each row below names its track.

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
| [Production security, cost and test effectiveness](../wiki/GeneralContext/Prompts/50-production-review.md) | director | TRACK50-001, TRACK50-002 | Measure concurrent bounds and finish the post/report/media actor and denial-side-effect matrix; continue measured baselines with production actions owner-gated |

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
| **Results scraper track 38**: same-night final scores from balldontlie's free tier, run on the human's PC, loaded through `nba-scraper/` and `SportsDataLoad` after a 14-game-day shadow proof | `hand` | `EVENTS-018`–`022`, `INFRA-010` | ADR 0046 | `Prompts/38-results-scraper.md`. Starts first; predictions 39–42 run during its shadow |

## Predictions

Users pick NBA winners, earn non-monetary points and are ranked; every game
shows "Our prediction" ([ADR 0037](../wiki/GeneralContext/Decisions/0037-predictions-module-and-batch-lambda.md)–[0040](../wiki/GeneralContext/Decisions/0040-predictions-track-answers.md); 0040 holds the human's answers).
Runs UI first ([ADR 0049](../wiki/GeneralContext/Decisions/0049-predictions-ui-first.md)):
39, then 42 and 43 with the launch, then the rest of 40, then 41. Nothing waits
for the results scraper (`Prompts/38`) to be live.
One row per track; its brief lists the units.

| Item | Mode | Task | Where it came from | Notes |
|---|---|---|---|---|
| **Predictions track 39**: the `predictions` module, picks and the tip-off lock, settlement and the points ledger, boards, the API contract, behind `PREDICTIONS_ENABLED=false` | `hand` | `PREDICTIONS-001`–`005`, `EVENTS-023`, `USERS-012` | ADR 0037, 0038 | `Prompts/39-predictions-1-backend-core.md`. Runs during `38`'s shadow |
| **Predictions track 40**: `SportsDataLoaded` on `PostEventBus`, the `PredictionsBatch` Lambda and daily run, the `picks_settled` notification, the `pick` post attachment | `hand` | `EVENTS-024`, `PREDICTIONS-006`, `INFRA-011`, `NOTIFICATIONS-003`, `POSTS-011` | ADR 0037 | `Prompts/40-predictions-2-batch-integrations.md`. `NOTIFICATIONS-003` and `POSTS-011` run early, with 42 and 43; the batch units after 43 (ADR 0049) |
| **Predictions track 41**: the `elo-mov-1` model, its out-of-sample backtest, live forecasts and the model record | `hand` | `PREDICTIONS-007`–`010` | ADR 0039 | `Prompts/41-predictions-3-elo-model.md`. After 40 (and after 43); first check the margin formula against 538's published ratings |
| **Predictions track 42**: "Our prediction", its record page and the pick control in the frontend, and dev forecasts | `hand` | `FRONTEND-061`–`064`, `PREDICTIONS-011` | ADR 0038, 0039, 0049 | `Prompts/42-predictions-4-pick-ui.md`. After 39 **UI built 2026-12-01** on `outstanding-track-42` (with `NOTIFICATIONS-003`, `POSTS-011`); lands on main per unit. |
| **Predictions track 43**: leaderboards, Beat the model, my picks, sharing, the settled notification's UI, and the launch | `hand` | `FRONTEND-065`–`068`, `INFRA-012` | ADR 0038 | `Prompts/43-predictions-5-boards-launch.md`. After 42; navigation decided in ADR 0040 (a Rankings item). Its launch unit follows its last UI unit, without waiting for 38, 40 or 41 (ADR 0049) `FRONTEND-065`–`068` built 2026-12-01 on `outstanding-track-42`; `INFRA-012` waits for them to land and deploy. |
| **Predictions track 44**: a machine-learning model compared with Elo (TabPFN, LightGBM, a Bayesian/Kalman rating model) | `hand` | — | ADR 0039 item 6 | **Parked** until 41 is live. `Prompts/44-predictions-6-ai-model.md` |

## Backend and infra

| Item | Mode | Task | Where it came from | Notes |
|---|---|---|---|---|
| **Break the posts → predictions import cycle**: `posts.models` → `data_link` → `predictions.service` → `users.service` → `media.models` → `posts.models`; `data_link.py` imports `predictions.service` at call time to avoid it | `hand` | — | POSTS-011 review (#219) | A small refactor of `users/` or `media/` imports, then a top-level import |
| **Give a shared pick's preview its lock time**: `PickPreviewView` has no `lock_at`, so an open pick's card shows no "Locks…"/"Locked" word | `hand` | — | FRONTEND-068 (#226), Director default | Backend field + the card's state word |
| **Name the game in a lone-void picks_settled notification**: the row reads "Your pick was not counted: the game was postponed." because no read gives `void_nba_game_id`'s teams (ADR 0040 item 7 wants "for BOS–MIA") | `hand` | — | FRONTEND-068 (#226), Director default | Expose the teams on the notification, or a cheap game read |

## Dropped: new-device security

`AUTH-002` and `AUTH-003` are dropped ([ADR 0035](../wiki/GeneralContext/Decisions/0035-outstanding-work-answers.md)): a challenge that withholds tokens needs an email path (SES, email MFA, a paid plan) the project rules out. Their task directories stay until a task branch removes them.

## Frontend

| Item | Mode | Task | Where it came from | Notes |
|---|---|---|---|---|
| **Notifications read state and an unread badge**: a `read_at` column, mark-read on open, an unread count, the badge on the header icon | `hand` | — | ADR 0048 item 4 | Not in v1. Needs a backend unit, then the badge on `FRONTEND-065`'s header icon |


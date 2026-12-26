---
type: reference
---

# fanwire — GeneralContext (project dictionary)

**Agent-facing, manager/thinking tier.** Most agents never read this file — it is the lookup for the agent doing the managing/thinking, not for a code-change subagent, which gets a hand-picked slice of `wiki/CodeContext/` instead.

## What `fanwire` is trying to be
`fanwire` is not just a sports discussion app — it's the first project run through an intentional AI-coding-factory process: every fact about the project lives in exactly one place in this wiki, and every non-trivial claim (a schema decision, a pattern choice, a security requirement) is written down as current-state fact rather than left to be re-derived or re-argued each session. `wiki/` (this folder's parent) is deliberately meant to be a template other projects can copy, not a one-off. The factory itself now exists as running infrastructure in `.ai/` — a Git-backed, CI-driven workflow with an explicit state machine, enforced per-role permissions and telemetry; start at `.ai/README.md`, and see the Process note below for what changed.

This file is the root of the project's map: the full state of its design and implementation.

## Process note

The agent-governance process that was drafted and deferred — because instruction-only "MUST NOT" rules have no technical backing — now exists as enforcement rather than prose, in `.ai/`:

- **Per-role write permissions** (`.ai/policy.json`) checked against the actual diff by `agentctl guard check`, in CI, in a workflow agents cannot modify. `.ai/`, `.github/`, `wiki/GeneralContext/` and `AGENTS.md` are never writable by an agent.
- **Test-first as a machine property**: after the test agent commits, CI must go *red* before any implementation is dispatched. A green baseline routes to manager review. See `.ai/docs/state-machine.md`.
- **Bounded retries** with a hard cap no task or manager can raise, and an explicit `ESCALATED` state.
- **No merge permission** anywhere in the system; every agent branch reaches `main` through a human-approved PR.
- **Telemetry** that agents cannot write, amend or under-report (`.ai/telemetry/`).

Current state of that system, including what has actually been proven by running it and what has not: `.ai/docs/handoff.md`. The reasoning behind it, and the protocol for reviewing or improving it: `.ai/docs/philosophy.md`.

`.ai/docs/permissions.md` closes with what is deliberately *not* enforced (read access, the Director's own session, GitHub repo settings a human must switch on). The `rules` branch's prose draft is superseded by `.ai/docs/` and can be retired.

## Project state, architecture, and the full stack

### Current state

Track 50 is parked while feature development resumes. The reviewed remediations are on main and deployed. The [completion decisions](Decisions/0051-track50-completion-and-overnight-authority.md) govern deferred work. The [handoff](Prompts/50-production-review.md) records the deployment and verification limits.
**The app is built and live** at `https://fanwire.daviddems.com`: the backend (`events/`, `users/`, `media/`, `posts/`, `notifications/`, `feed/`, `search/`), the CDK `infra/` app, and the frontend, styled. **Every planned frontend unit is merged**, and the Outstanding-work tracks are finished. It works, with small known issues; what is left is `TODO/02-backlog.md`. **Predictions are live since 2026-12-02** (`INFRA-012`, #251; [ADR 0049](Decisions/0049-predictions-ui-first.md)): picks are taken, lock at tip-off and settle by themselves after each sports-data load and daily at 15:00 UTC (track 40, `INFRA-011`); "Our prediction" comes from track 41's `elo-mov-1`, live since 2026-12-04: forecasts for the next 7 days' games, and its out-of-sample backtest on the model page (`0x09b`). Final scores arrive the same night from the results scraper, live since 2026-12-02 (`wiki/CodeContext/Modules/0x02f-events-results-operations.md`). Since 2026-10-05 every merge to `main` that changes a deployable path deploys through `.github/workflows/deploy.yml`, behind a human's approval. For the deploy record, see the Timeline (`Timeline/2026-09.md`, `2026-10.md`, `2026-11.md`); for account state, `wiki/CodeContext/Modules/0x00c-architecture-aws-account.md`; before any AWS command, `Architecture/deploy-traps.md`.

**The goal is the app, built by hand, one track at a time**: the Outstanding-work tracks are finished ([ADR 0035](Decisions/0035-outstanding-work-answers.md)) and what is left runs in the order of `Prompts/29-outstanding-work.md`; the agent workflow (`.ai/`) serves it. It ran two tasks end to end in September; every unit since 2026-09-23 was run by hand from Claude Code instead, to avoid metered API cost (`Architecture/director-sessions.md`). It was reviewed for safety, performance and cost on 2026-10-08 (`.ai/docs/handoff.md` §10; the human's decisions are ADRs [0023](Decisions/0023-human-gates-on-agent-work.md)–[0026](Decisions/0026-agent-models-cli-pin-and-spend-controls.md)): what was agreed is handoff §10.3, and `MEDIA-002` ran as the first real task (USD $2.65, handoff §10.5). **Since 2026-10-09 the project is hybrid** (`Architecture/work-modes.md`): code is hand-run on the human's subscription, the automated pipeline is kept for small cheap tasks, and the API pays only for narrow helper calls (four on Haiku, the Director review on Sonnet). Live briefs: "Task prompts" below.

### Business rules
`wiki/GeneralContext/Architecture/business-rules.md` — the full source requirements (accounts, posts, events, feed, notifications, search, images). The product scope behind them (an NBA discussion app, the stack, media uploads in v1, one sports-data source) is [ADR 0032](Decisions/0032-product-scope-nba-discussion-app.md).

### Module map (implementation decisions — this is what `wiki/CodeContext/Modules/` holds)
| Module | Owns | Depends on | File |
|---|---|---|---|
| `architecture` (no module, cross-cutting) | module boundaries, AWS topology, event bus, connection rule, account state | — | `wiki/CodeContext/Modules/0x00-architecture.md` (index) and its `0x00a`–`0x00c` parts |
| `users/` | Profiles, follows, durable lifecycle authority/work | Cognito (identity), `media/` (profile picture) | `wiki/CodeContext/Modules/0x01-users.md` |
| `events/` | `Team`, `Game` | A Kaggle NBA dataset and the results scraper's same-night finals, loaded into Postgres; nothing internal | `wiki/CodeContext/Modules/0x02-events.md` (index) and its `0x02a`–`0x02f` parts |
| `posts/` | `Post`, `PostLike`, `EventMention`, `Report` | `users/`, `events/`, `media/` (via IDs/interfaces only) | `wiki/CodeContext/Modules/0x03-posts.md` |
| `media/` | `Media` | S3, GuardDuty Malware Protection, Pillow | `wiki/CodeContext/Modules/0x04-media.md` |
| `notifications/` | `Notification`, `NotificationPreference` | `PostEventBus`, SES | `wiki/CodeContext/Modules/0x05-notifications.md` |
| `ratings/` | `PlayerRating`, `PlayerSeasonRating`, `TeamSeasonRating` | `events/` (its reads `rating_games`, `player_names`, `team_eras`); refreshed by the predictions batch | `wiki/CodeContext/Modules/0x0A-ratings.md` |
| `feed/` | nothing (computes over `posts/`, `users/`) | — | `wiki/CodeContext/Modules/0x06-feed.md` |
| `search/` | nothing (indexes `users/`, `posts/`, `events/`) | Postgres `tsvector` | `wiki/CodeContext/Modules/0x07-search.md` |

No module reaches into another module's tables directly — see `wiki/CodeContext/Modules/0x00-architecture.md` "Connection rule."

### Standards (the "why" behind every module decision)
- **Design principles** — SOLID, DRY/KISS/YAGNI, fail-fast, 12-factor, security baseline: `wiki/CodeContext/Standards/design-principles.md`
- **Security** — self-managed AWS security requirements: `wiki/CodeContext/Standards/security.md`
- **Gang of Four patterns** — all 23 GoF patterns mapped to this app's domain, module layout, connection rule: `wiki/CodeContext/Standards/gof-patterns.md`
- **AWS Stack** — backend/frontend language choices, AWS services, sports-data ingestion pipeline: `wiki/CodeContext/Standards/aws-stack.md`
- **Build & Deployment** — container strategy, CI/CD wiring, the deploy workflow: `wiki/CodeContext/Standards/build-deployment.md`, with its packages part and five runbook parts (SPA rebuild, NAT AMI upgrade, post-deploy migrations and sports data, deploy setup, image-pipeline timing)

### Frontend UI (look and feel)
`wiki/CodeContext/FrontendUI/`: the reference for styling units; start at its `index.md`. The human's look-and-feel and brand decisions are ADRs [0010](Decisions/0010-lowercase-brand-name.md)–[0018](Decisions/0018-ui-adjustments-2026-11-07.md) (the lowercase name, the palette and its measured contrast, the `ui-design` skill, the brand mark, the look and feel, `InlineAlert`'s id, team icons, navigation and the home rail, the 2026-11-07 adjustments), with [0050](Decisions/0050-stats-presentation.md) for stats (the minimum figures first, tall whole-row entries, no link underlines, and the review loop: the read-only `ui-evaluator` skill writes findings, the human answers each, and the `ui-dev` skill builds the approved ones), and [0052](Decisions/0052-ui-review-verdicts.md) for the first review's verdicts and track 51's section-by-section build. They outrank the folder. `branding.md` and its three parts are the brand research and asset how-to (the assets are under `brand/`, the colour scripts under `brand/tools/`); the rest is `direction.md`, `tokens.md` with `tokens-contrast.md` and `tokens-check.md`, `typography.md`, `layout.md`, `components.md` and its four parts, `accessibility.md`, and `verification.md` with `verification-browser.md`. They describe the app as built.

### Architecture & operations (GeneralContext-only — not handed to code-change subagents)
- **Business rules**: `wiki/GeneralContext/Architecture/business-rules.md`
- **Incident runbook**: `wiki/GeneralContext/Architecture/incident-runbook.md` (index) and its parts `incident-runbook-response.md` (GuardDuty-finding response, priority-of-suspicion order, containment commands naming the deployed resources), `-rollback.md`, `-restore.md` (the restore drill) and `-inventory.md` (resources, alarms, known gaps).
- **Dev auth setup**: `wiki/GeneralContext/Architecture/dev-auth-setup.md`: the human-created real Cognito dev user pool that local dev and browser testing use (no emulator or fake, [ADR 0020](Decisions/0020-real-aws-services-for-local-development.md)).
- **Decisions**: `wiki/GeneralContext/Decisions/`: the human's product, process and agent-system decisions, one numbered ADR per file (`NNNN-short-title.md`), each with its context, choice and consequences. A decision lives there once; everything else links to it.
- **Weekly reviews**: `wiki/GeneralContext/Architecture/weekly-reviews.md`: the two copy-pastable prompts the human runs by hand about weekly, one for the `wiki-review` skill and one for the read-only `ai-review` skill (`.claude/skills/`). No scheduled run.
- **Rating model**: `wiki/GeneralContext/Architecture/rating-model-findings.md` (how the Fanwire Rating is fitted, what worked and what did not) and `rating-model-search.md` (the plan for a large search with many agents and machines).
- **Work modes**: `wiki/GeneralContext/Architecture/work-modes.md`: **read before planning any unit.** The three modes (`hand` on the subscription, the default; `auto` through the pipeline for small cheap tasks; `director` for the system itself), what each costs, the cheap automations and their constraints, and how work is handed on and planned ([ADR 0027](Decisions/0027-work-modes.md)).
- **Director sessions**: `wiki/GeneralContext/Architecture/director-sessions.md`: how a hand-run, human-supervised session does a unit (the loop, the gates, the guard per commit, sibling PRs, browser rows, standing limits) and who pays for which mode.
- **Making one thing faster**: `wiki/GeneralContext/Architecture/performance-optimization.md`: choose a bottleneck from the measured ranking, explain it, prove the fix with counts, lock it in.
- **Performance evidence from AWS**: `wiki/GeneralContext/Architecture/performance-aws-runbook.md`: read-only commands for what production records about its own speed, and three optional changes with their cost.
- **Deploy traps**: `wiki/GeneralContext/Architecture/deploy-traps.md`: the traps that catch a deploy or an AWS session. Read before any AWS command.
- **GitHub automation setup**: `wiki/GeneralContext/Architecture/github-automation-setup.md` (index): the repository settings the `.ai/` pipeline depends on and why, in five parts: `github-automation-setup-actions.md` (which workflows run, action pinning, fork-PR approval, `action_required` on bot-authored PRs), `-secrets.md` (and the repository-vs-environment trap), `-ruleset.md` (aggregate required checks, the solo-repo approval bypass), `-renovate.md` and `-tasks.md` (running and stopping a task, its cost). The one part of the agent system not under version control, so not diffable and not testable.
- **Repository cutover**: `wiki/GeneralContext/Architecture/repo-cutover.md`: the human's CUT-12 procedure, from freeze and snapshot (`.ai/bin/cutover_snapshot.py`) to the new repository's settings, deploy trust, first deploy and the private archive.

### Task prompts
`wiki/GeneralContext/Prompts/` holds full briefs for Director and hand-run sessions. Each is self-contained: a fresh session reads its own file plus whatever that file names. New prompts start from **`_template.md`**, whose sections are the ones the early briefs proved out, each with a one-line note on what belongs there.

**Lifecycle** (`Architecture/work-modes.md` "How work is handed on and planned"):

- **One live prompt per active thread** of work. A second session on the same thread continues its prompt instead of starting a new one.
- **A session that stops mid-thread updates its prompt** before it ends: a dated *Update* note at the top, and "Where things stand" corrected, so the next session starts cold from the file.
- **A finished prompt is deleted.** The timeline (`Timeline/`) records when it finished, and git keeps its text.

Live:

- [Production review, track 50](Prompts/50-production-review.md) is parked. Its handoff preserves the release evidence, pending owner decisions and the retired overnight-run record.
- **[The Fanwire Rating, track 57](Prompts/57-fanwire-rating.md)** (2026-12-18): Fanwire's own player and team power rating since 1979-80; built and on the site with the best rule found so far ([0x0Ad](../CodeContext/Modules/0x0Ad-ratings-experiments.md)); the ranking will be improved, and `PREDICTIONS-013` and `PREDICTIONS-014` remain. Design in [fanwire-rating-design](Architecture/fanwire-rating-design.md), findings in [ratings-research](Architecture/ratings-research.md).
- **[Ball Knowledge, track 53](Prompts/53-ball-knowledge.md)** (2026-12-14): a daily basketball rarity game beside predictions, not yet built ([ADR 0053](Decisions/0053-ball-knowledge.md); findings in [ball-knowledge-research](Architecture/ball-knowledge-research.md)).
- **[Weighted random home feed, 54](Prompts/54-weighted-random-feed.md)** (2026-12-18): replaces the follows-only feed with a seeded, engagement-and-recency-weighted sequence that favours followed authors two to one and resets on a follow change ([ADR 0056](Decisions/0056-weighted-random-feed.md)). FEED-004 and FRONTEND-084 are built and land through #388 and #389; the tuning pass and cost review on live data are left.
- **[Cold-start load, 55](Prompts/55-cold-start-load.md)** (2026-12-18): a fixed first-load order (user, text-only feed, images and linked stats, then notifications, games, picks), a loading wheel, and skeleton-grid navigation pages; diagnosis first, not yet built ([ADR 0057](Decisions/0057-cold-start-load-order.md)).
- **[Performance infrastructure, 58](Prompts/58-performance-infrastructure.md)** (2026-12-26): traces, scenarios, critical paths and a ranked bottleneck list from local runs, so a later session can find a slow path and prove a fix; built, and waiting for its last merges; it optimises nothing itself ([ADR 0061](Decisions/0061-performance-measurement-infrastructure.md)).
- **`29-outstanding-work.md`**: the tracks left (`44`, parked; `53`), and the rules every one of those sessions shares. The eight Outstanding-work tracks, the final track (`48`) and the docs graph (`49`) are finished. Account deletion is live since 2026-11-26 (#124, cutover 2026-11-05); how it was switched on and how to roll it back: [account-lifecycle-activation](Architecture/account-lifecycle-activation.md).
- **`04-cheap-automations.md`**: the four Haiku 5.5 automations are built and live. Proving two fixes live needs API spend, so it is parked ([ADR 0035](Decisions/0035-outstanding-work-answers.md)). `jev` stays off.
- **`06-nba-data.md`**: sports data on the Eoin Moore Kaggle dataset. Nothing left to build: the API-SPORTS clean-up merged (#75) and the daily Kaggle refresh (`EVENTS-008`) is live; what is left is the human's (`TODO/01-for-you.md` §1). It holds the dataset's quirks and the human's data decisions.
- **The predictions tracks** (2026-11-19): users pick NBA winners, earn points and are ranked, and every game shows "Our prediction" with its honest record ([ADR 0037](Decisions/0037-predictions-module-and-batch-lambda.md)–[0040](Decisions/0040-predictions-track-answers.md); 0040 holds the human's answers, so the sessions run without asking). Backend core (`39`), pick UI (`42`), boards (`43`) and the batch that settles picks by itself (`40`) are finished, and predictions are live since 2026-12-02 ([ADR 0049](Decisions/0049-predictions-ui-first.md)). `41`, the Elo model `elo-mov-1`, is live since 2026-12-04 and finished: its margin formula checked against 538's own ratings, its full backtest in [0x09c](../CodeContext/Modules/0x09c-predictions-backtest-results.md), and its weaknesses backlog rows; brief 41 and the `39-predictions-*` parts are retired. `44`, a machine-learning model, stays parked.

### Timeline
`wiki/GeneralContext/Timeline/`: the project's history as `changelog` volumes, one physical line per milestone with its PRs cited as `fanwire-archive#N`: [2026-09](Timeline/2026-09.md), [2026-10](Timeline/2026-10.md), [2026-11](Timeline/2026-11.md), [2026-11b](Timeline/2026-11b.md), [2026-12](Timeline/2026-12.md). A volume that would pass 1,000 words is followed by another (`2026-11b.md`), never trimmed.

## Explicitly out of scope for v1
- Standalone `Player`/`PlayerSeasonStat` tables — see `wiki/CodeContext/Modules/0x02-events.md`.
- Moderation workflow beyond the `Report` flag — see `wiki/CodeContext/Modules/0x03-posts.md`.
- A fallback sports data source — NBA data comes from one Kaggle dataset, per [ADR 0032](Decisions/0032-product-scope-nba-discussion-app.md), with the results scraper as the current season's second writer of final scores ([ADR 0047](Decisions/0047-results-scraper-second-source.md)).

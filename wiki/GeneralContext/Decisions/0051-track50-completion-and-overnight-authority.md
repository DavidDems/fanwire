---
type: decision
---

# 0051 — Track 50 completion and overnight authority

Decision: 2026-12-07, the owner. These answers govern the remaining production
review. They amend Track 50's earlier proposed acceptance, not its recorded
measurements or the repository's worker enforcement.

## Context

The owner merged #273, landing the reviewed concurrency, notification recovery,
batch, and viewer-cache evidence. The remaining work needs explicit delivery,
cost, abuse, observability and interactive-authority choices. Earlier exclusions
protected tracks 40 and 41 while those sessions were active. The next Director
will work overnight without the owner available to answer or confirm actions.

## Choice

1. **Scope release.** Allow scoped infrastructure, predictions backend and
   migration changes, coordinated with any active sessions. This removes the
   former track 40/41 exclusions, not task path guards. Director spec amendments
   must precede affected units. Main merges, deployments, grants and secret
   changes remain the owner's actions.
2. **Settlement notifications.** Keep the current best-effort behaviour; accept
   occasional missing or duplicate notifications. Revisit after a user report
   or abuse incident. TRACK50-008 receives a documented disposition instead of
   durable replay, an outbox, or deduplication work. Preserve the recovery and
   duplicate-delivery regression evidence already landed.
3. **Diagnostic target.** Minimal API route/status/latency and CDN delivery/cache
   diagnostics, excluding sensitive fields, privately stored with 14-day
   retention for new diagnostic logs. Do not weaken existing security or audit
   retention. Exclude bodies, authorization, cookies, raw identifiers/IPs and
   sensitive query/path values; prefer route templates and allowlisted fields.
4. **Additional AWS budget: US$0.** Use existing resources and document anything
   that cannot fit. This also constrains proposed alarms and diagnostic
   ingestion, storage and delivery. Reusing a service or being below a free-tier
   allowance does not establish zero incremental cost. Where the target above
   cannot fit, document the gap and owner steps rather than enable paid work or
   silently relax privacy or retention.
5. **Cost/latency evidence.** Local tests and existing read-only telemetry are
   sufficient. Accept unknown production per-view costs until traffic grows or
   a performance complaint occurs. No production workload, upload or synthetic
   request is authorized to fill this denominator. Label estimates and missing
   measurements; do not claim measured production savings.
6. **Prediction write limit.** Implement a hard transactional per-user limit
   before Track 50 closes. The concurrency characterization does not meet this
   requirement. Create a separate scoped implementation unit with real
   PostgreSQL concurrent evidence. Preserve configured limits and existing
   semantics except where required to enforce the bound. This answer concerns
   the prediction write limiter; it does not establish hard bounds for posts,
   reports or uploads.
7. **Mutation testing.** Keep it advisory. Address the pilot dependency findings
   through a Director dependency PR, with the lockfile diff reviewed. Record
   coverage and runtime before considering a required gate. No new dependency
   may enter through a unit PR.
8. **Historical errors.** Investigate available evidence, then accept remaining
   historical uncertainty if current checks are healthy. Reopen if errors
   recur. Do not invent a root cause or treat a lack of datapoints as health.
9. **Interactive authority.** Inventory actual authority, run inert synthetic
   checks, preserve worker enforcement and accept the trusted Director model
   within owner-authorized tasks. Revisit when credentials or tools change.
   Prompt adherence is not a technical sandbox.

The prior private UI finding remains Low priority, with a December 17, 2026
remediation target. Its private contract and reproduction stay in the security
reporting channel. Keep the advisory private through fix deployment and
verification; publication remains the owner's decision. A CVE request does not
authorize publication. No public regression or PR may disclose sensitive
details before that decision.

## Overnight execution authority

The Director delegates coding to worktree subagents, keeps its own context
focused on acceptance and review, and continues until authorized work is
exhausted or an absolute blocker prevents every remaining item. A blocked item
does not stop independent work. Choose documented or sensible implementation
defaults and record them in PR bodies; do not ask the unavailable owner.

Create an isolated PR per unit. Related units may merge into one topic bundle
for the owner's morning review; keep unrelated topics separate. Only reviewed,
fully green PRs may merge into a dedicated integration branch, using normal
merge commits. Never merge into main or bypass required review/checks.

Use a durable 30-minute retry scheduler targeting the same session, with
duplicate-work prevention and a completion marker. It can attempt resumption
after a limit resets, not bypass the limit. Retire only that run's timer when
finished or when all remaining work needs owner action.

AWS access is read-only through the existing authenticated SSO profile. Never
invoke workloads or change production, grants or secrets. Compile exact
PowerShell AWS commands for the owner to review and run in the morning.
If authentication expires, record the missing evidence and continue.

Run only focused local tests and applicable lint/types under the desktop's RAM
constraint; publish branches and use GitHub CI for full and combined suites.
If local memory is insufficient, move verification to CI and record the limit.
Do not dispatch workers or the orchestrator, enable jev, stash, force-push, use
admin merge, handle secret values, or deploy CDK.

## Consequences

The Director must reconcile stale task specs in separate amendment PRs before
starting affected work. Accepted risks are completion dispositions with explicit
revisit triggers, not claims of improved delivery, lower cost or stronger
technical isolation. The hard prediction limit remains a closure requirement;
pending owner releases and the dated private follow-up must stay visible.
The active brief owns progress; the backlog owns the queue; the overnight
runbook owns execution steps.

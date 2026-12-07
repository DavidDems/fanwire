# TRACK50-013

## Outcome and start gate

ADR 0051 requires a hard transactional prediction limit before Track 50 closes. Merge this Director amendment reviewed and fully green into `outstanding-track-50-followup` before starting. The hand branch incorporates that integration base. Audit base: `8b16f92`. Main merges and production actions remain owner-only.

## Existing contract and real caller

`routes.put_pick` resolves the game, then calls the injected `PickCountRateLimiter` on the request session, calls `service.write_pick`, and commits that same session. Enforce the configured touched-pick-row bound across concurrent sessions through that transaction. Preserve the default 300 and strict database-clock one-hour predicate, all-status counting, edit/delete behavior and response precedence. The rule counts recent rows, not every edit; same-row churn remains an explicit limitation. No new schema or dependency is needed in this scope. If implementation truly requires either, stop that part and request a separate Director amendment; do not widen the task.

## Regression evidence

Use disposable real PostgreSQL, synthetic actors and the real API/dependency path. Release 20 eligible same-user writes at a test-only cap of five; assert exactly five accepts, 429 rejections, matching accepted game identities, no rejected mutation and no emitted events. Cover near saturation, independent users, no global serialization, exact expiry, edit/delete/re-pick semantics, rollback and subsequent progress. Verify a failed transaction releases synchronization without persisting a pick or consuming capacity. Compare prediction/ledger state for rejection where applicable.

Preserve TRACK50-001 historical overshoot in the audit. Any updated characterization or one-SQL-statement limiter assertion must be a disclosed test-only commit; prove removing synchronization permits the intended overshoot regression rather than merely asserting a chosen SQL spelling.

## Roles and delivery

The test agent writes only the three named test files. The implementation agent writes only the four named application files and starts in a separate explicit worktree at the Director's committed red-test SHA; it cannot change tests. The context maintainer writes only the named picks/reads module reference. All paths fit existing worker roles; no role may edit standards, dependencies, task specs or enforcement. Agents cannot use git, push, open PRs, dispatch workflows, access production or handle secrets. Strip every GIT_* variable from git subprocesses in any agent-system test; this unit requires none.

Director verification is focused touched-file tests and applicable lint/types plus per-role guards from each worktree. CI supplies full and combined suites under the desktop RAM constraint. Record reviewed SHA and actual results. Keep hand-state ledgers on the agent branch/integration; exclude them from main-targeted topic landing content.

## Failure and rollback

Reject a solution that changes normal window/edit semantics, serializes different users globally, leaves synchronization held after rollback, or exceeds the configured cap. Fix/review before integration. Production deployment and post-release checks are owner actions; if normal writes regress, the owner may revert the content fix through normal review, explicitly restoring the previously approximate risk. No production call, grant, secret change, schema change or deployment is part of this unit.

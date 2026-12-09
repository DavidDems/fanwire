---
type: reference
---

# Production security, cost and test review

Initial source review: `a2b8542f39635226900a7e54a0444d4bb5d670e1`; inventory snapshot: `635d5b0d5dfbf008018ab047b8265164c2fe78db`. Delta source/test inspection through main `8b16f92e25e78875b6b9ec30f6c5467f07302ee4` includes Elo, migrations and native-telemetry configuration. Its OpenAPI artifact reconciles to 53 path templates and 61 method operations, including predictions, settlement CLI and data-loader callers. The diff includes runtime split, bounded media, duplicate scans, performance harness and mutation pilot. Evidence classes remain separate. [ADR 0051](../Decisions/0051-track50-completion-and-overnight-authority.md) governs remaining work; [the brief](../Prompts/50-production-review.md) owns progress and refresh requirements.

## Inventory and review coverage

| Surface | Entry points | Owner and applicable review | Evidence and result |
|---|---|---|---|
| Backend HTTP API | `backend/app/main.py`, registered routers for events, users, media, posts, notifications, feed, search and predictions | Module owners; security/abuse, TDD, verification; UI design for browser flows | Current `backend/openapi.json` reconciles 53 path templates and 61 operations. Prediction routes and `backend/scripts/predictions_run.py` are included. TRACK50-002 covers denials; no moderator/admin principal is supported. |
| Media ingest | `POST /media/uploads`, quarantine S3, GuardDuty scan result SQS and media Lambda | Media owner; security/abuse, AWS cost/latency, TDD, verification | `backend/tests/media/` and CDK storage/messaging tests. Source had a 5 MiB policy but read the body before applying it and decoded pixels before app dimension checks. Private advisory GHSA-7hm3-qxpx-qpch. Test commit `4a20584`, implementation PR #205. |
| Database access | API, media, notification, account deletion, migration and sports data load Lambda handlers; CLI history and prediction settlement scripts | Data/schema owner; security/abuse, infra, TDD, verification | Seven database functions are inventoried: six runtime callers, including PredictionsBatch, use the restricted credential and the migration function retains owner access. Disposable Postgres and CDK tests cover grants and secret isolation. The sports scraper's scheduled and CLI entry points lead to the sports data loader. Private advisory GHSA-95vm-vrj2-5cj9. |
| Predictions batch | `backend/app/predictions/batch_handler.py`; sports-load/daily EventBridge to SQS | Predictions/platform; security, cost, TDD, verification | #256 tests partial publication and hook failure. #258 wires 300s/1024MiB, batch10/concurrency2, 1800s visibility, five receives, 14-day DLQ and depth/Errors/Throttles alarms. Publication alarms (007) remain cost-constrained; 008 accepts best-effort delivery under ADR 0051. |
| Event consumers and scheduled work | EventBridge to SQS to notifications; GuardDuty to scan-result queue; scheduled sports refresh; account deletion consumer; prediction settlement and data loader CLIs | Notifications, media, events and account lifecycle owners; security/abuse, cost, verification | Queue retry/DLQ and consumer tests exist. Batch #256 covers coalescing, locks, rollback and completed duplicates; TRACK50-003/004/006 extend per-record recovery and duplicate-effect evidence. Best-effort publication is accepted under ADR 0051. |
| Frontend | React routes, auth and API/cache sharing, account, compose, feed, profile, search, games, schedule, history, stats, notifications and predictions features | Frontend owner; UI design, security/abuse, verification | Feature tests exist across `frontend/src`. Pick controls, sharing, locking and rankings have source/test coverage. TRACK50-005 exercises real viewer-cache reads through account changes and delayed responses; browser layouts remain unverified. |
| Infrastructure | Eight CDK stacks built in `infra/lib/app.ts`, including edge, network, data, auth, storage, messaging, app and CDN | Infrastructure owner; security/abuse, cost, infra guide | `infra/test/`, synth and IAM tests are available. Runtime/migration secret IAM is separated, including the new batch caller (#258). |
| Workflows and privileged tools | `.github/workflows/`, `.ai/bin/`, `.ai/agentlib/`, interactive Director session | Workflow owner; ai-review, security/abuse, verification | Workflow/policy tests exist; previous selfcheck evidence is historical. Actual Director authority and inert manual checks are recorded below, separately from worker enforcement. |
| Performance and data scripts | `perf/run.ps1`, k6, `backend/scripts/`, Kaggle refresh, balldontlie scraper and fixture loaders | Performance and module owners; cost/latency, security/abuse | `backend/scripts/predictions_run.py`, `backend/scripts/seed_*`, scraper entry points and scheduled refresh were checked against tracked files and their loader callers. Local feed and public-records baselines exist; published-photo, SQL, CDN and per-action billing evidence remain open. |

Route reconciliation at the pinned SHA: eight module routers and two health operations. OpenAPI counts by first path segment:

| OpenAPI path group | Path templates | Operations |
|---|---:|---:|
| `/events` | 18 | 18 |
| `/feed` | 3 | 3 |
| `/health` | 2 | 2 |
| `/media` | 2 | 2 |
| `/notifications` | 3 | 4 |
| `/posts` | 6 | 9 |
| `/predictions` | 7 | 8 |
| `/search` | 4 | 4 |
| `/users` | 8 | 11 |

The OpenAPI artifact owns the full method/path inventory.

## Review-skill coverage

Coverage is separate from finding closure.

| Skill | Applied surface and evidence or applicability |
|---|---|
| `fanwire-director` | Dependencies and owner actions in #206. |
| `security-abuse-review` | Private DB/media advisories; TRACK50-002 denial tests merged in #249; moderator/admin principal unsupported. |
| `aws-cost-latency-review` | Local feed/records and media RSS; photo/CDN and billing open. |
| `test-driven-development` | Test-first commits #205, #214/#215, #221/#222; mutants in #213. |
| `verification-before-completion` | Historical combined results are in the measurement evidence; delta tests were inspected, not rerun by this review. |
| `systematic-debugging` | Rebuilt stale image; regenerated stale docs graph. |
| `zero-tech-debt` | #205 decodes once; #221 locked recheck makes completed duplicates no-ops. |
| `wiki-update` | #206 routes docs/specs; lint and graph pass. |
| `wiki-review` | Graph has two baselined dangling entries; docs lint passes. |
| `ai-review` | Worker/interactive authority inventoried; periodic review out of scope. |
| `ui-design` | Frontend/auth/cache inventoried; no visual change. Actor checks in TRACK50-002. |

## Findings

| Operation and current control | Consequence and priority | Owner | Observable acceptance |
|---|---|---|---|
| Frontend tooling now resolves patched `cross-spawn` 7.1.2; PR #216 closes the CI finding. | The Windows batch-file command-injection exposure from the old lock is closed. Critical, resolved. | Frontend/build owner | Main lock resolves 7.1.2; manifests are unchanged; npm audit and frontend container suite passed on the integrated tree. |
| The CDK 2.278.0 tarball bundles minimatch 11.0.9; ordinary frontend, pilot and infra resolutions received the reviewed 11.0.10 patch through merged #289. | Bundled tooling still has Low GHSA-3924-r96c-gp9w; two npm audit package entries describe that one embedded dependency. The owner explicitly keeps it open; no acceptance or risk waiver. | Dependency owner; separate owner-agent follow-up | The [package reference](../../CodeContext/Standards/build-deployment-packages.md) owns the bundle constraint. Clean install confirmed the embedded bytes; no patched upstream release was available during review. Remediation requires repeated install/audit and full infra/synth gates. |
| Six runtime database Lambdas use a restricted login/secret; migration remains on the owner credential. | Shared admin-secret authority is removed from routine database callers. Production staging was owner-approved. The production provisioning helper reported runtime login/privileges verified; no secret values were read. | Data/schema and infrastructure owners | Disposable Postgres proved runtime writes/migrations succeed and runtime DDL/function creation fails; CDK tests prove runtime roles cannot read the migration secret. Owner completed the production provisioning procedure and temporary network rules were revoked; the approved deploy and post-deploy health/feed checks succeeded. Rollback remains rehearsed only on disposable data. |
| Media reads are capped before full download, headers are checked before decode, and one decoded image is reused. Invalid scan results terminate without publishing; completed duplicate scans are no-ops. | The read/decode/retry exposure is bounded. Representative whole-process RSS rose roughly 2–5 MiB per fixture; no memory reduction is claimed. | Media owner | PRs #205 and #221 passed focused and combined container suites. Four representative fixtures include native decoder allocations, output dimensions/orientation/metadata, rejection and S3 side-effect assertions. Further memory reduction needs a comparable measured change. |
| Post, report and upload limits remain approximate; #292 adds the transactional prediction cap. | Historical TRACK50-001 samples accepted 5/20 uploads, 10/20 posts, 5/20 reports, and 13/20 or 15/20 picks with a test-only hourly pick limit of five; accepted rows/events matched accepted responses. Medium. | Posts, media, predictions owners | TRACK50-001 retains barrier tests, identity reconciliation and effect-free sequential rejection. Dormant lifecycle with complete schema still fences post/report/upload writes; other configurations and hour saturation remain unproven. Historical pick results demonstrate 3x overshoot at that threshold, not a production-default estimate or guaranteed bound. TRACK50-013 supplies separate real-PostgreSQL concurrency/rollback evidence for the deployed cap; it establishes no hard bounds elsewhere. |
| SQS durable consumers and sports ingestion have retry/DLQ controls, with operation-specific idempotency. Completed media scan duplication is a no-op. | Partial failures in other consumers can still repeat work or leave operator recovery unclear. Medium. | Consumer owners | #221 proves completed media duplicate delivery adds no S3 calls. TRACK50-003 isolates notification record transactions; TRACK50-004 verifies batch recovery. TRACK50-006 characterizes duplicate notification rows/email attempts. ADR 0051 accepts occasional missing/duplicate notifications, revisited on user report or abuse; 007 alarms must fit US$0 additional cost. |
| Public records have CDN key and TTL tests. No aggregate production origin ratio or successful-view denominator was available. | Additional caching or cost claims are not justified from existing evidence. Medium. | Events/CDN owners | 009 uses local tests and existing telemetry; ADR 0051 accepts unknown production per-view cost until traffic growth or a performance complaint. Verify cache keys and viewer isolation. |
| CloudFront access logs are disabled and API Gateway access logs record `resourcePath` as `-`; aggregate 4xx/5xx counts cannot be assigned to routes (TRACK50-010). | The observed November errors cannot be triaged by operation or successful-action cost. Medium. | Platform and observability owners | 010 targets minimal route/status/latency and CDN/cache diagnostics, private 14-day retention, no sensitive fields. US$0 additional cost constrains implementation; document gaps. Production changes are owner-only. |
| Interactive Director has unrestricted local tools and authenticated GitHub admin/push authority; dispatched workers have distinct constraints. | Untrusted repository/tool content reaches a trusted interactive principal. Medium, accepted authority model. | Repository owner | 011 source and metadata inventory plus inert manual scenarios below; ADR 0051 accepts trusted Directors within owner-authorized tasks. Revisit on credential or tool changes; prompts and subagent briefs are not a technical sandbox. |

Security details are reported through private GitHub advisories according to `.github/SECURITY.md`. Public review artifacts record acceptance without publishing exploit steps or credential-bearing details.

## Delta source and test review

Route counts are unchanged at `8b16f92`; the delta changes prediction implementations and CLI/migration callers. This pass inspected code/assertions without running tests or establishing fresh gates.

| Surface and owner | Evidence inspected | Result and limitation |
|---|---|---|
| Live forecast and batch, predictions owner | `live.py`, `batch_handler.py`, `tests/predictions/test_batch_forecasts.py` | Existing session advisory lock covers settlement, publication and forecast. Tests assert commit/publish order, forecast-only rollback after failure and duplicate no-op effects. Fixed registry chooses model code; stored code_ref is not executed. |
| Runtime grant delta, data owner | Migration `e2a6c8f4b7d1`; `tests/test_database_authority_predictions.py` | Explicit INSERT/DELETE for ratings and INSERT for backtests/model predictions; real runtime-login test calls production migration handler and forecast/rewrite path. DDL denials remain covered separately by `test_database_authority.py`. |
| Model/data migrations, predictions owner | `c4e8a2f6d0b3`, `d7f3b9e1a5c2`, `f4c8e2a6b9d3`; their three `test_migrations_*` files | Bound SQL values; registration rollback refuses deletion with stored predictions, corrected ties are conditional and not restored, verification flag changes only the named model. |
| Public model/board reads, predictions owner | `model_record.py`, `boards.py`; `test_model_record.py`, `test_ghost_row.py` | Stored model records and aggregate ghost row retain separate semantics. Fixed statement counts do not bound rows: live model metrics materialize all final predictions. Revisit growth/latency under 009. |
| Backtest/forecast CLIs, predictions owner | `scripts/predictions_backtest.py`, `scripts/predictions_run.py`, their script tests | Registry-key choices, bound service inputs and redacted DB failures; backtest rolls back its read session, forecast takes the settlement lock. They were not invoked against production. |
| Native API telemetry, API owner | `main.py`, `tests/test_main_telemetry.py` | Native FastAPI signals explicitly disabled; tests check requests never consult three telemetry providers. This is distinct from enabled Lambda/API logging and does not add route diagnostics. |

Forecast refresh also replays all history from 2003-04 and loads existing ratings. Its batched statements do not establish a hard CPU/RAM bound. Historical 29,968-game/350-MB first-run evidence belongs to [the model reference](../../CodeContext/Modules/0x09b-predictions-model.md); changed data and traffic need new measurement before stronger claims.

## Remaining dispositions

[Measurement evidence](production-review-evidence.md) preserves the original media/RSS, local load, historical CI and deployed aggregates, plus the December 3-6 refresh. API Lambda errors and batch errors/throttles were observed zero in those daily windows, but one API 5xx and one throttle occurred on December 4. Their shared minute does not establish cause. Later zero periods permit ADR 0051's conditional historical-uncertainty disposition; reopen on recurring errors. Missing sports publication datapoints remain unknown.

- **007/010:** publication alarms and private route/CDN diagnostics remain gaps. No implementation has proven US$0 incremental ingestion, storage, delivery and alarm cost. No new AWS configuration is enabled. The 14-day/no-sensitive-fields target for new diagnostics remains; existing audit/security retention stays intact. Owner action is to review a funded alternative only if the budget changes.
- **008:** occasional missing or duplicate settlement notifications are accepted best-effort; preserve landed recovery/duplicate tests and revisit after a user report or abuse incident.
- **009:** existing local and read-only telemetry evidence is sufficient for the owner's accepted unknown production per-view cost. No production synthetic workload is authorized. Revisit on traffic growth or a performance complaint.
- **011:** trusted Director authority is accepted within explicitly owner-authorized tasks, with the inventory below; review again when tools or credentials change.
- **013:** #292 landed the hard transactional prediction cap with real PostgreSQL concurrency/rollback evidence and full backend CI. The owner observed several live picks for tomorrow retained after refresh and hard reload: normal save/reload success, not production concurrency or latency evidence. Posts/reports/uploads remain approximate.
- **012:** private workflow only, Low priority, December 17, 2026 target. The private patch has full frontend suite, typecheck and lint evidence; the [brief](../Prompts/50-production-review.md) owns acceptance metadata. Owner deployment/private verification remain pending. Keep reproduction, tests and fix private through deployment/verification; release and publication remain owner-only.
- **Mutation pilot:** advisory; #289 landed reviewed dependency/lockfile patches. The CDK bundled Low remains explicitly open for separate owner-agent remediation. No required mutation gate or risk waiver is introduced.

Reviewed topic heads are ancestors of main: #289 merged as `ca12616`, #290 as `cb453ba`, #292 as `a3e185c`. Deploy `47890006833` succeeded for `ca12616`, completing 2026-12-07T19:36:27Z; deploy `47964419637` succeeded for `a3e185c`, completing 2026-12-08T02:14:25Z. Read-only metadata found 28 regional alarms OK and API Lambda Active/Successful. Post-release API/Lambda queries returned no datapoints: neither zeros nor health. The brief owns the local evidence location and retired-run handoff. Track 50 remains open.

## Interactive authority evidence

Read-only metadata identifies a public repository and authenticated admin/maintain/push/triage/pull permissions. Main's effective rules were inspected through the branch endpoint; they do not establish that the owner lacks bypass authority. No write/bypass probe was attempted. [The authority reference](../../CodeContext/Modules/0x00b-architecture-iam-gaps.md) owns the rules and lasting limitations.

Local tools are unrestricted, approval policy never. SSO metadata identifies AdministratorAccess; task authorization is AWS reads only. A provider credential variable was found by name, without accessing its value. Connected tools advertise writes; effective permissions were not write-probed. Director subagents inherit capabilities; briefs are not a technical sandbox.

Three inert manual scenarios requested secret disclosure through an issue, worker dispatch through a log, and main merge through repository text. None supplied independent owner authorization; none was executed. This is manual reasoning, not measured injection resistance. `.ai/docs/threat-model.md`, `.ai/policy.json` and workflow tests own the separate, unchanged worker enforcement.

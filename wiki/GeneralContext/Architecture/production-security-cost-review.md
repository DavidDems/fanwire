---
type: reference
---

# Production security, cost and test review

This review records evidence for Track 50 at source revision `a2b8542f39635226900a7e54a0444d4bb5d670e1`, after predictions PR #192. Source inspection, local tests, synthesis, AWS observations and production measurements are distinct evidence classes. No production request or billing data was available for this review.

## Inventory and review coverage

| Surface | Entry points | Owner and applicable review | Evidence and result |
|---|---|---|---|
| Backend HTTP API | `backend/app/main.py`, routers for events, users, media, posts, notifications, feed, search and predictions | Module owners; security/abuse, TDD, verification; UI design for browser flows | `backend/openapi.json`, route authorization tests and module test suites exist. The complete actor/object/field matrix remains open. |
| Media ingest | `POST /media/uploads`, quarantine S3, GuardDuty scan result SQS and media Lambda | Media owner; security/abuse, AWS cost/latency, TDD, verification | `backend/tests/media/` and CDK storage/messaging tests. Source had a 5 MiB policy but read the body before applying it and decoded pixels before app dimension checks. Private advisory GHSA-7hm3-qxpx-qpch. Test commit `4a20584`, implementation PR #205. |
| Database access | API, media, notification, account deletion, migration and sports data load Lambda handlers; CLI history and prediction settlement scripts | Data/schema owner; security/abuse, infra, TDD, verification | `infra/lib/app-stack.ts` marks six Lambda functions as database readers. Each reads the same admin DB secret. Sports scraper data is loaded through the sports data loader. Red tests at `f26dd5a` cover separate grants and secret access. Private advisory GHSA-95vm-vrj2-5cj9. |
| Event consumers and scheduled work | EventBridge to SQS to notifications; GuardDuty to scan-result queue; scheduled sports refresh; account deletion consumer; prediction settlement and data loader CLIs | Notifications, media, events and account lifecycle owners; security/abuse, cost, verification | Queue retry/DLQ and consumer tests exist. Concurrent duplicate and partial-failure bounds need explicit verification for durable or costly effects. |
| Frontend | React routes, auth and API/cache sharing, account, compose, feed, profile, search, games, schedule, history, stats, notifications and predictions features | Frontend owner; UI design, security/abuse, verification | Feature tests exist across `frontend/src`. Trace auth, user-controlled rendering, URL and shared cache isolation during authorization unit. |
| Infrastructure | Eight CDK stacks built in `infra/lib/app.ts`, including edge, network, data, auth, storage, messaging, app and CDN | Infrastructure owner; security/abuse, cost, infra guide | `infra/test/`, synth and IAM tests are available. Database secret IAM is not separated at the pinned source. |
| Workflows and privileged tools | `.github/workflows/`, `.ai/bin/`, `.ai/agentlib/`, interactive Director session | Workflow owner; ai-review, security/abuse, verification | Workflow and agent policy tests exist. `python .ai/bin/agentctl.py selfcheck` passed locally. Worker authority is policy-checked; interactive Director credentials and write authority need a distinct review. |
| Performance and data scripts | `perf/run.ps1`, k6, `backend/scripts/`, Kaggle/scraper source and fixture loaders | Performance and module owners; cost/latency, security/abuse | Local synthetic smoke passed. It is a regression harness, not production evidence. Feed, published-photo and public-records representative p95/cost baselines remain open. |

The tracked inventory includes predictions backend routes and the merged predictions UI. The scraper CLI and scheduled refresh both lead to the sports loader. The database caller inventory also includes scripts that read and write the database outside Lambda. Route inventory is sourced from `backend/openapi.json` and registered routers, not inferred from feature folders alone.

Route reconciliation at the pinned SHA: `backend/app/main.py` registers eight module routers and two health operations; `backend/openapi.json` contains 53 path templates and 61 method operations. Counts by first path segment:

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

This count reconciles every OpenAPI path to a registered router or `main.py` health handler. The OpenAPI artifact is the full method/path inventory; the table above is a compact check against accidental omissions.

## Review-skill coverage

Coverage is separate from finding closure.

| Skill | Applied surface | Evidence or applicability |
|---|---|---|
| `fanwire-director` | Dependencies and owner actions in #206. |
| `security-abuse-review` | Private DB/media advisories; authorization matrix TRACK50-002 open. |
| `aws-cost-latency-review` | Local feed/records and media RSS; photo/CDN and billing open. |
| `test-driven-development` | Test-first commits #205, #214/#215, #221/#222; mutants in #213. |
| `verification-before-completion` | Combined backend/frontend, infra and `.ai` results above. |
| `systematic-debugging` | Rebuilt stale image; regenerated stale docs graph. |
| `zero-tech-debt` | #205 decodes once; #221 locked recheck makes completed duplicates no-ops. |
| `wiki-update` | #206 routes docs/specs; lint and graph pass. |
| `wiki-review` | Graph has two baselined dangling entries; docs lint passes. |
| `ai-review` | Worker/interactive authority inventoried; periodic review out of scope. |
| `ui-design` | Frontend/auth/cache inventoried; no visual change. Actor checks in TRACK50-002. |

## Findings

| Operation and current control | Consequence and priority | Owner | Observable acceptance |
|---|---|---|---|
| Frontend tooling resolves vulnerable `cross-spawn` 7.0.6. CI's existing `npm audit --audit-level=critical` gate caught it on this source revision. | A Windows batch-file spawn can be command-injected. Critical dependency finding, primarily developer-tooling exposure. | Frontend/build owner | Lock resolves patched 7.1.2, manifests remain unchanged, npm critical and high audits pass, frontend container suite stays green. PR #216. |
| Every DB Lambda reads the same administrator secret. RDS is private and security groups restrict network access, but those controls do not constrain SQL privileges after credential compromise. | Runtime compromise can exercise migration-level DDL. High. | Data/schema and infrastructure owners | Each caller uses an explicitly granted principal. Normal writes and all migrations work. Runtime schema/table/function creation and Alembic version mutation fail in disposable PostgreSQL. Synth proves runtime roles cannot read migration credentials. Cutover and rollback are rehearsed. |
| Media worker obtains the full S3 object and decodes image data before app-level dimensions are checked. Encoded upload and queue redrive limits already exist. | Oversized-but-encoded-valid inputs increase peak process memory and repeat-work cost. High. | Media owner | Reject oversized declared and streamed objects without reading past cap; check format, frames, edge and pixel count from headers before decode; successful output preserves EXIF orientation and strips metadata; rejected event leaves no public object; retries terminate; duplicate delivery is idempotent. Measure whole-process RSS including native decoder allocations on the same representative inputs. |
| Post, report, upload and prediction limits use per-user count-then-write in some paths. Some request paths also hold lifecycle/user row fences through insert. | Limits may be approximate in configurations without those fences. Document actual concurrency behavior per operation before tightening. Medium. | Posts, media, predictions owners | Concurrent disposable requests verify the declared hard/soft bound, response, persisted rows and emitted events for both lifecycle-enabled and supported alternate mode. |
| SQS durable consumers and sports ingestion have retry/DLQ controls, with operation-specific idempotency. | Partial failures can repeat work or leave operator recovery unclear. Medium. | Consumer owners | Duplicate delivery and failure at every durable side-effect boundary show stable stored state; retries terminate; alarms identify queue/consumer and recovery steps. |
| Public records have CDN key and TTL tests. No aggregate production origin ratio or successful-view denominator was available. | Additional caching or cost claims are not justified from existing evidence. Medium. | Events/CDN owners | Capture representative public-record view denominator, origin requests, bytes, p95 and cache behavior before recommending cache changes. Verify query key variants and viewer isolation. |
| Interactive Director can act with the owner's session authority. Automated worker path policy and workflow credentials are independently constrained. | Repository prompt/log content and interactive tools require review against actual credentials and available write actions. Medium. | Repository owner | Enumerate interactive tools and credential-bearing calls. Exercise synthetic authorization and confirm each external write requires owner-directed action. Keep workflow tests as separate evidence. |

Security details are reported through private GitHub advisories according to `.github/SECURITY.md`. Public review artifacts record acceptance without publishing exploit steps or credential-bearing details.

## Evidence and open work

The media red tests reproduced five missing-bound cases on ordinary image fixtures. The implementation in PR #205 passed all 95 media tests in a disposable PostgreSQL/Moto test container. Before and after measurements used the same four fixtures, Pillow 13.0.0, Linux container memory limit of 1 GiB, SQS handler, PostgreSQL and Moto. Process high-water RSS includes native Pillow buffers.

| Fixture | Bytes | Before peak RSS | After peak RSS | Before handler time | After handler time |
|---|---:|---:|---:|---:|---:|
| EXIF-oriented 4032×3024 JPEG | 622,418 | 301,440 KiB | 306,836 KiB | 1,296 ms | 436 ms |
| 4096×4096 JPEG | 864,321 | 356,456 KiB | 358,724 KiB | 756 ms | 527 ms |
| 1536×1024 RGBA PNG | 1,258,092 | 178,492 KiB | 183,272 KiB | 850 ms | 618 ms |
| EXIF-oriented 4032×3024 WebP | 281,032 | 399,176 KiB | 402,896 KiB | 935 ms | 623 ms |

One sample per image is insufficient to claim a reliable latency change. The peak RSS increased by roughly 2–5 MiB per fixture because the header-open image object is retained and decoded once in the processing step. Each successful run made one GetObject, two PutObject and one DeleteObject call; duplicate sequential delivery made no additional S3 calls. Outputs retained expected dimensions and orientation and stripped metadata. The measurement does not include upstream transfer or AWS GuardDuty/billing. Memory reduction is not demonstrated. A lower memory envelope needs a separate measured optimization before asserting a cost benefit.

The database red tests show the current runtime login lacks needed write grants on a migrated disposable database. CDK red tests show no separate runtime secret. Phase 1 implementation adds retained secret/grants and owner provisioning, with 13 focused Postgres tests passing. Phase 2 switches five runtime Lambda callers and keeps migration on the owner credential, with 151 focused CDK tests passing. The combined infra suite passed 505 tests. PRs #214 then #215 stage the change. Production provisioning, live grants and cutover remain owner-gated and unverified.

Local perf `load` run on 2026-12-01 used 20 VUs for 3 minutes against the existing synthetic dataset (300 users, 30 teams, 600 games, 20,500 posts, 6,000 follows and 30,000 likes) and completed 25,162 successful scenario requests with 0% failed requests and 100% checks. Feed open (`GET /feed?limit=20`) recorded 10,075 requests, p95 113.20 ms and p99 139.70 ms. Other request counts were game 5,026, profile 3,771, post search 2,517, account search 1,258 and post create 2,515. Run-wide k6 transfer counters were 181,234,162 response bytes and 19,120,334 request bytes; these include setup and warmup and are not attributable per route. This measures the local app/database path only. SQL statements per operation, browser/CDN cache hits, published-photo delivery, public-records view, Lambda/downstream attempts and AWS billing were not collected, so cost per successful action and production latency remain unknown. No optimization is supported by this single baseline. The local load harness stored its first same-host baseline and tore down its isolated perf services; no AWS or Cognito calls were made. Mutation testing in PR #213 passed two clean offline runs per language: 6/6 backend mutants in 4.47 and 4.32 seconds and 2/2 frontend mutants in 29.01 and 13.32 seconds, with zero uncovered, equivalent, timed-out or surviving mutants. No hosted CI minutes were used. The pilot remains advisory. Its isolated lockfile's moderate minimatch advisory is disclosed in PR #213.

AWS read-only identity used profile `fanwire-workload` in `ca-central-1`. RDS reports one available, private PostgreSQL 18.3 instance with IAM database authentication disabled. CloudFormation confirms the eight Fanwire stacks and lists the App stack's six database functions (API, media, notifications, account deletion, migration and sports-data load), plus non-database functions. The Data stack has one generated database secret, alongside the origin-verification and Kaggle secrets. Read-only Lambda configuration checks found all six database functions use the same secret ARN. No secret value was read. Effective PostgreSQL grants and role-specific secret policies remain to be checked read-only by exact physical identifiers.

The media full-suite run initially failed because the direct Docker invocation omitted `DATABASE_URL`, required by the test settings fixture. The corrected invocation passed. Local `python .ai/bin/agentctl.py selfcheck` and docs lint passed after the audit was indexed and included in the docs graph.

The advisory mutation pilot covers eight media-state tests and six frontend auth tests. On two clean network-disabled runs, mutmut 3.9.0 killed all six Python mutants in 4.47 and 4.32 seconds. Stryker/Vitest killed both frontend mutants in 29.01 and 13.32 seconds. Both targets reported zero survivors, uncovered, equivalent or timed-out mutants. No CI minutes were used. The isolated frontend lock contains 183 packages and reports two moderate npm audit findings through minimatch GHSA-g3hv-75wg-m249. See mutation pilot PR #213. No required gate is proposed pending owner review of that dependency and hosted-runner timing.

Combined-preview verification (2026-12-01): a local temporary tree combined PRs #216, #214, #215, #205, #213 and #206 on the pinned source revision, including the concurrent media duplicate fix from #221. Forced container rebuilds passed backend 3,833/3,833 and frontend 3,840/3,840. Infrastructure passed 505/505 plus TypeScript build, lint, CDK synth and zero-vulnerability npm audit; `.ai` passed 2,075 with 115 skipped and selfcheck passed. The earlier backend result from a reused image is superseded and was not acceptance evidence. This is local integration evidence only. The PRs remain unmerged and no production state was changed.

Extended local load run (2026-12-01, PR #222 harness): 20 VUs for 3 minutes against the same synthetic seed (300 users, 30 teams, 600 games, 20,500 posts, 6,000 follows, 30,000 likes). It completed 19,662 successful scenario iterations, with 0% failed HTTP requests and 100% checks. Public records (`GET /events/records`) recorded 934 requests, p95 61.17 ms and p99 76.42 ms. Feed recorded 7,488 requests, p95 196.94 ms; this differs from the earlier run's 113.20 ms and is not evidence of a regression because the workload changed to include records and the runs were not controlled A/B samples. The first extended run established a same-host baseline. Global transfer counters were 172,068,385 response bytes and 14,943,999 request bytes, including setup/warmup and not attributable per endpoint. No SQL counts/plans, per-route bytes, cache behavior, CDN/photo delivery, downstream attempts or AWS billing were measured. It is local app/database evidence only; no optimization or production cost claim follows.

Pending owners: merge #216 before #213, #214 and #215 can clear the critical audit baseline; review #206; merge #205 before #221. Review #214 and perform the approved production staging/rehearsal before #215; approve deployment and observe production behavior. Route-level actor authorization and concurrency inventory remain open. Feed and public-records local load are measured; published-photo delivery, SQL work, cache behavior, downstream attempts and AWS billing remain unobserved. Refresh all rows against integrated `main` before retiring Track 50. Scoped hand-unit specs TRACK50-001 (concurrent bounds) and TRACK50-002 (actor and denial side effects) are on the active backlog row and require this Director PR to merge before dispatch.

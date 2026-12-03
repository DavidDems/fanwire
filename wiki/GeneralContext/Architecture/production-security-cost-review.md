---
type: reference
---

# Production security, cost and test review

The initial source review was pinned to `a2b8542f39635226900a7e54a0444d4bb5d670e1`; this refresh reconciles the integrated code through `f9e103d728da027567bf1ab22bcffb9aa8ef92db`. The current OpenAPI artifact still reconciles to 53 path templates and 61 method operations. Predictions routes, settlement CLI, scraper/data-loader callers and scheduled refresh are included in the inventory. The intervening diff includes the database runtime split, bounded media processing, duplicate scan handling, performance harness and mutation pilot. Source inspection, local tests, synthesis, AWS observations and production measurements remain separate evidence classes.

## Inventory and review coverage

| Surface | Entry points | Owner and applicable review | Evidence and result |
|---|---|---|---|
| Backend HTTP API | `backend/app/main.py`, registered routers for events, users, media, posts, notifications, feed, search and predictions | Module owners; security/abuse, TDD, verification; UI design for browser flows | Current `backend/openapi.json` reconciles 53 path templates and 61 operations. Prediction routes and `backend/scripts/predictions_run.py` are included. TRACK50-002 adds denial-side-effect evidence; full privileged-actor coverage remains open. |
| Media ingest | `POST /media/uploads`, quarantine S3, GuardDuty scan result SQS and media Lambda | Media owner; security/abuse, AWS cost/latency, TDD, verification | `backend/tests/media/` and CDK storage/messaging tests. Source had a 5 MiB policy but read the body before applying it and decoded pixels before app dimension checks. Private advisory GHSA-7hm3-qxpx-qpch. Test commit `4a20584`, implementation PR #205. |
| Database access | API, media, notification, account deletion, migration and sports data load Lambda handlers; CLI history and prediction settlement scripts | Data/schema owner; security/abuse, infra, TDD, verification | Six database functions are inventoried: five runtime callers use the restricted credential and the migration function retains owner access. Disposable Postgres and CDK tests cover grants and secret isolation. The sports scraper's scheduled and CLI entry points lead to the sports data loader. Private advisory GHSA-95vm-vrj2-5cj9. |
| Event consumers and scheduled work | EventBridge to SQS to notifications; GuardDuty to scan-result queue; scheduled sports refresh; account deletion consumer; prediction settlement and data loader CLIs | Notifications, media, events and account lifecycle owners; security/abuse, cost, verification | Queue retry/DLQ and consumer tests exist. Concurrent duplicate and partial-failure bounds need explicit verification for durable or costly effects. |
| Frontend | React routes, auth and API/cache sharing, account, compose, feed, profile, search, games, schedule, history, stats, notifications and predictions features | Frontend owner; UI design, security/abuse, verification | Feature tests exist across `frontend/src`. Trace auth, user-controlled rendering, URL and shared cache isolation during authorization unit. |
| Infrastructure | Eight CDK stacks built in `infra/lib/app.ts`, including edge, network, data, auth, storage, messaging, app and CDN | Infrastructure owner; security/abuse, cost, infra guide | `infra/test/`, synth and IAM tests are available. Database secret IAM is not separated at the pinned source. |
| Workflows and privileged tools | `.github/workflows/`, `.ai/bin/`, `.ai/agentlib/`, interactive Director session | Workflow owner; ai-review, security/abuse, verification | Workflow and agent policy tests exist. `python .ai/bin/agentctl.py selfcheck` passed locally. Worker authority is policy-checked; interactive Director credentials and write authority need a distinct review. |
| Performance and data scripts | `perf/run.ps1`, k6, `backend/scripts/`, Kaggle refresh, balldontlie scraper and fixture loaders | Performance and module owners; cost/latency, security/abuse | `backend/scripts/predictions_run.py`, `backend/scripts/seed_*`, scraper entry points and scheduled refresh were checked against tracked files and their loader callers. Local feed and public-records baselines exist; published-photo, SQL, CDN and per-action billing evidence remain open. |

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
| `security-abuse-review` | Private DB/media advisories; TRACK50-002 denial-side-effect tests merged in #249; full privileged-actor coverage remains open. |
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
| Frontend tooling now resolves patched `cross-spawn` 7.1.2; PR #216 closes the CI finding. | The Windows batch-file command-injection exposure from the old lock is closed. Critical, resolved. | Frontend/build owner | Main lock resolves 7.1.2; manifests are unchanged; npm audit and frontend container suite passed on the integrated tree. |
| Five runtime database Lambdas use a restricted login/secret; migration remains on the owner credential. | Shared admin-secret authority is removed from routine database callers. Production staging was owner-approved. The production provisioning helper reported runtime login/privileges verified; no secret values were read. | Data/schema and infrastructure owners | Disposable Postgres proved runtime writes/migrations succeed and runtime DDL/function creation fails; CDK tests prove runtime roles cannot read the migration secret. Owner completed the production provisioning procedure and temporary network rules were revoked; the approved deploy and post-deploy health/feed checks succeeded. Rollback remains rehearsed only on disposable data. |
| Media reads are capped before full download, headers are checked before decode, and one decoded image is reused. Invalid scan results terminate without publishing; completed duplicate scans are no-ops. | The read/decode/retry exposure is bounded. Representative whole-process RSS rose roughly 2–5 MiB per fixture; no memory reduction is claimed. | Media owner | PRs #205 and #221 passed focused and combined container suites. Four representative fixtures include native decoder allocations, output dimensions/orientation/metadata, rejection and S3 side-effect assertions. Further memory reduction needs a comparable measured change. |
| Post, report, upload and prediction limits use per-user count-then-write in some paths; their concurrent behavior is not a hard cap. | Requests may exceed configured limits under races. A fresh local run of the pending TRACK50-001 tests accepted 5/20 uploads, 10/20 posts, 5/20 reports, and 15/20 picks with a test-only hourly pick limit of five; accepted rows/events matched accepted responses. Medium. | Posts, media, predictions owners | TRACK50-001 must retain concurrent disposable cases and report observed maxima. The prediction result demonstrates 3x overshoot at this test threshold, not a production-default estimate or a guaranteed upper bound. Any hard-cap change needs a separately reviewed implementation spec. |
| SQS durable consumers and sports ingestion have retry/DLQ controls, with operation-specific idempotency. Completed media scan duplication is a no-op. | Partial failures in other consumers can still repeat work or leave operator recovery unclear. Medium. | Consumer owners | #221 proves completed media duplicate delivery adds no S3 calls. Other consumer side-effect boundaries still need duplicate and partial-failure tests, terminating retries and actionable queue/consumer alarms. |
| Public records have CDN key and TTL tests. No aggregate production origin ratio or successful-view denominator was available. | Additional caching or cost claims are not justified from existing evidence. Medium. | Events/CDN owners | Capture representative public-record view denominator, origin requests, bytes, p95 and cache behavior before recommending cache changes. Verify query key variants and viewer isolation. |
| CloudFront access logs are disabled and API Gateway access logs record `resourcePath` as `-`; November aggregate 4xx/5xx counts cannot be assigned to routes. | The observed November errors cannot be triaged by operation or successful-action cost. Medium. | Platform and observability owners | For a synthetic request, prove route attribution in API logs and a representative CDN request in access logs or an approved sampled alternative. Review privacy, retention and cost before enabling production logging. |
| Interactive Director can act with the owner's session authority. Automated worker path policy and workflow credentials are independently constrained. | Repository prompt/log content and interactive tools require review against actual credentials and available write actions. Medium. | Repository owner | Enumerate interactive tools and credential-bearing calls. Exercise synthetic authorization and confirm each external write requires owner-directed action. Keep workflow tests as separate evidence. |

Security details are reported through private GitHub advisories according to `.github/SECURITY.md`. Public review artifacts record acceptance without publishing exploit steps or credential-bearing details.

## Evidence and open work

AWS read-only observations in `ca-central-1` found an enabled CloudFront distribution with access logging disabled. From 2026-11-01 through 2026-12-01 UTC it reported 9,152 requests and 39,381,670 response bytes. The average of daily 4xx-rate statistics was 38.538%; this is not a request-weighted rate and cannot be attributed without access logs. WAF metrics showed 334 Common Rule Set blocks and 547 Known Bad Inputs blocks, which do not explain all CloudFront errors. API Gateway reported 1,730 requests, 90 4xx and 12 5xx; all 12 5xx were on November 27. Its access logs recorded `resourcePath` as `-`, so the affected routes are unknown. The API Lambda showed zero errors and 214 invocations that day. These observations predate the December 1 deployment and do not establish a current incident. CloudWatch route attribution and CDN access logs remain an owner-reviewed observability decision.

Cost Explorer returned account/service totals, not Fanwire request attribution or a successful-action denominator. No per-action cost or savings claim is supported. AWS reads did not inspect secret values and no production writes, deployments or paid runs were performed by this review.

The media red tests reproduced five missing-bound cases on ordinary image fixtures. The implementation in PR #205 passed all 95 media tests in a disposable PostgreSQL/Moto test container. Before and after measurements used the same four fixtures, Pillow 13.0.0, Linux container memory limit of 1 GiB, SQS handler, PostgreSQL and Moto. Process high-water RSS includes native Pillow buffers.

| Fixture | Bytes | Before peak RSS | After peak RSS | Before handler time | After handler time |
|---|---:|---:|---:|---:|---:|
| EXIF-oriented 4032×3024 JPEG | 622,418 | 301,440 KiB | 306,836 KiB | 1,296 ms | 436 ms |
| 4096×4096 JPEG | 864,321 | 356,456 KiB | 358,724 KiB | 756 ms | 527 ms |
| 1536×1024 RGBA PNG | 1,258,092 | 178,492 KiB | 183,272 KiB | 850 ms | 618 ms |
| EXIF-oriented 4032×3024 WebP | 281,032 | 399,176 KiB | 402,896 KiB | 935 ms | 623 ms |

One sample per image is insufficient for latency claims. Peak RSS increased roughly 2–5 MiB per fixture. A successful run made one GetObject, two PutObject and one DeleteObject call; a completed duplicate made no extra S3 calls. Dimensions, orientation and metadata stripping were verified. No memory reduction is demonstrated.


Local perf `load` used 20 VUs for 3 minutes against 300 users, 30 teams, 600 games, 20,500 posts, 6,000 follows and 30,000 likes. The feed-only run completed 25,162 successful scenario requests with no failures; feed open recorded 10,075 requests at p95 113.20 ms/p99 139.70 ms. Global transfer counters were 181,234,162 response bytes and 19,120,334 request bytes, including setup/warmup. SQL work, cache hits, published-photo delivery, downstream attempts and billing were not collected; no per-action cost or optimization claim follows.




Combined local preview passed backend 3,833, frontend 3,840, infrastructure 505, and `.ai` 2,075 tests (115 skipped), plus infra build/lint/synth/audit and `.ai` selfcheck. This is local integration evidence.

Extended local load run (2026-12-01, PR #222 harness): 20 VUs for 3 minutes against the same synthetic seed (300 users, 30 teams, 600 games, 20,500 posts, 6,000 follows, 30,000 likes). It completed 19,662 successful scenario iterations, with 0% failed HTTP requests and 100% checks. Public records (`GET /events/records`) recorded 934 requests, p95 61.17 ms and p99 76.42 ms. Feed recorded 7,488 requests, p95 196.94 ms; this differs from the earlier run's 113.20 ms and is not evidence of a regression because the workload changed to include records and the runs were not controlled A/B samples. The first extended run established a same-host baseline. Global transfer counters were 172,068,385 response bytes and 14,943,999 request bytes, including setup/warmup and not attributable per endpoint. No SQL counts/plans, per-route bytes, cache behavior, CDN/photo delivery, downstream attempts or AWS billing were measured. It is local app/database evidence only; no optimization or production cost claim follows.

Owner disposition remains open for the unexplained November 27 API 5xx and high CloudFront daily 4xx statistics, because current log fields cannot attribute either to routes or actions. The implementation PRs for database authority, media bounds, duplicate media delivery, performance harness and advisory mutation pilot are integrated. TRACK50-001 remains pending with its spec correction merged in #248; TRACK50-002's authorization tests are merged in #249. Photo delivery, SQL work, cache behavior, downstream attempts, per-successful-action billing and complete consumer partial-failure coverage remain unobserved. Keep the Track 50 brief active through TRACK50-001 and the final audit refresh against integrated main, including changes since the reviewed source.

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

## Findings

| Operation and current control | Consequence and priority | Owner | Observable acceptance |
|---|---|---|---|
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

The database red tests show the current runtime login lacks needed write grants on a migrated disposable database. CDK red tests show no separate runtime secret. Implementation and cutover rehearsal remain open. Local synthetic perf smoke passed, but the tested workload is not one of the three representative cost baselines and no AWS billing aggregate was used. Mutation testing evaluation has no completed, reviewed result.

AWS read-only identity used profile `fanwire-workload` in `ca-central-1`. RDS reports one available, private PostgreSQL 18.3 instance with IAM database authentication disabled. CloudFormation confirms the eight Fanwire stacks and lists the App stack's six database functions (API, media, notifications, account deletion, migration and sports-data load), plus non-database functions. The Data stack has one generated database secret, alongside the origin-verification and Kaggle secrets. The deployed template therefore matches the source finding that migration and runtime callers share one DB secret. No secret value was read. Effective PostgreSQL grants and deployed Lambda role policies remain to be checked read-only by exact physical identifiers.

The media full-suite run initially failed because the direct Docker invocation omitted `DATABASE_URL`, required by the test settings fixture. The corrected invocation passed. Local `python .ai/bin/agentctl.py selfcheck` and the initial docs lint passed before this audit addition. Re-run docs lint after the audit file is indexed and included in the docs graph.

Pending owners: complete DB staged grant/provisioning and rollback; rerun media memory and simultaneous duplicate-delivery checks; finish route-level actor authorization and concurrency inventory; collect feed, published photo and public records baselines on the established harness/host; finish repeatable mutation runs and survivor triage. Refresh all rows against integrated `main` before retiring Track 50.

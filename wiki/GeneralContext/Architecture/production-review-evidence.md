---
type: reference
---

# Production review measurement evidence

This file owns the recorded measurements supporting the [production review](production-security-cost-review.md). Source/test inspection, local test results and deployed observations are separate evidence classes. [ADR 0051](../Decisions/0051-track50-completion-and-overnight-authority.md) defines accepted unknowns and the US$0 additional AWS budget.

## Historical measurements

AWS read-only observations in `ca-central-1` found an enabled CloudFront distribution with access logging disabled. From 2026-11-01 through 2026-12-01 UTC it reported 9,152 requests and 39,381,670 response bytes. The average of daily 4xx-rate statistics was 38.538%; this is not a request-weighted rate and cannot be attributed without access logs. WAF metrics showed 334 Common Rule Set blocks and 547 Known Bad Inputs blocks, which do not explain all CloudFront errors. API Gateway reported 1,730 requests, 90 4xx and 12 5xx; all 12 5xx were on November 27. Its access logs recorded `resourcePath` as `-`, so the affected routes are unknown. The API Lambda showed zero errors and 214 invocations that day. These observations predate the December 1 deployment and do not establish a current incident. Diagnostic requirements and the zero-cost constraint are in ADR 0051.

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

Read-only SSO evidence for December 1-2 UTC: API counts were 50/222, 4xx 0/41 and 5xx 13/0. CloudFront requests were 719/410 and bytes 1,149,735/1,267,463. Daily 4xx averages were 72.46%/10.98%, 5xx 1.81%/0%; these are daily statistics, not an attributed successful-action denominator. Access logging remained disabled. No batch invocation/error/throttle datapoints were returned for that period; absence is not proof of a successful run. Deployed configuration grouped the six runtime database secret references together and migration separately. No secret value or SQL grant was read during that refresh.

## Read-only refresh: December 3-6, 2026 UTC

Existing SSO telemetry was read on December 7 without generating requests, invoking workloads or reading secret values. Daily periods below are UTC. These aggregates cannot identify a successful feed open, photo publication or records view.

| Day in December | API requests | API 4xx / 5xx | API Lambda errors / throttles | PredictionsBatch invocations / errors / throttles | CDN requests / bytes downloaded |
|---|---:|---:|---:|---:|---:|
| 3 | 354 | 3 / 0 | 0 / 0 | 8 / 0 / 0 | 833 / 8,930,350 |
| 4 | 196 | 2 / 1 | 0 / 1 | 5 / 0 / 0 | 948 / 1,735,359 |
| 5 | 235 | 0 / 0 | 0 / 0 | 4 / 0 / 0 | 2,337 / 18,338,768 |
| 6 | 4 | 1 / 0 | 0 / 0 | 2 / 0 / 0 | 19 / 84,559 |

API daily p95 latency was 6,367.8 / 6,328.6 / 1,302.6 / 6,293.1 ms respectively. Small daily samples and mixed routes prevent user-flow attribution or a regression comparison. API 5xx and Lambda throttling both occurred at 04:19 UTC on December 4; coincidence is correlation, not an established cause. API Lambda error metrics were zero in each measured daily period. The later zero-valued error periods are positive observations; the four requests on December 6 do not establish general health. Historical root causes remain unresolved. ADR 0051 permits accepting that uncertainty after the available investigation; reopen on recurrence, including another 5xx/throttle episode.

Predictions publication-failure sums were zero on all four days. SportsDataLoadedPublishFailed returned no datapoints despite sports-loader invocation counts of 2 / 3 / 3 / 1 and zero Lambda error/throttle sums; publication health is unknown. A metric with no datapoints is not zero. All 29 existing alarms reported OK when inspected; this is alarm state, not proof every operation succeeded. Neither publish-failure metric has a dedicated alarm.

The deployed API access-log format includes source IP, caller, user, request time, method, resource path, status, response length and request ID; the group retains 30 days. No corresponding values are reproduced here. CloudFront logging remains off. The existing default format and reported missing resourcePath do not satisfy route-template diagnostics. TRACK50-010's target remains private new diagnostic logs retained 14 days, with bodies, authorization, cookies, raw identifiers/IPs and sensitive path/query values excluded. Existing security/audit retention must not be weakened. No enabled logging or alarm change has proven zero incremental cost, so this review changes neither configuration nor retention.

## Evidence limits and dispositions

The [audit](production-security-cost-review.md) owns findings and the [active brief](../Prompts/50-production-review.md) owns PRs, reviewed revisions and pending gates. These historical measurements and aggregate refresh do not prove a new implementation or optimization. ADR 0051 accepts best-effort settlement notifications until a user report or abuse incident, and unknown production per-view cost until growth or a performance complaint. Fixed and variable costs remain unallocated; there is no measured production savings claim.

The historical security-alert snapshot identified two moderate minimatch findings confined to the mutation-pilot lock, two CodeQL high URL-substring findings in test assertions, and Scorecard workflow/review/protection classifications. They are triage evidence, not a fresh vulnerability scan. Dependency remediation needs its separate Director PR. The actual main ruleset and trusted-checkout worker design, rather than classic protection's 404 or Scorecard classifications alone, determine the authority review.

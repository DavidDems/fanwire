---
name: aws-cost-latency-review
description: Review AWS cost and user latency for Fanwire query, caching, media, polling, fan-out or retry changes and existing workload audits.
---

# AWS cost and latency review

1. Pick the user-visible outcome and its denominator. For feed and records reads, count successful views. For uploads, count published images. Record the dataset, page size, concurrency, cache warmth, revision and measurement period so a second run can reproduce the comparison.
2. Trace the actual cost drivers. On a feed open, count browser requests, transferred bytes, SQL statements and rows examined as page size increases. Inspect a representative query plan on disposable data. For a public records view, count origin requests and cache hits, list every input that changes the response and prove viewer isolation. For a photo, measure object reads/writes, scans, peak memory, Lambda GB-seconds and repeated work.
3. Compare the same workload before and after. Use the [performance harness](../../../perf/README.md) for local endpoint p95/p99. Measure browser-visible latency separately when the client changes. Preserve fixed costs as a separate line. Attribute variable cost for all attempts, including failed and retried work, to the successful outcomes. Record region, rates, source and period for currency estimates.
4. Set the cheapest reliable regression check for the observed failure. Query counts, bounded fan-out, cache key variants and idempotent handling can have deterministic tests. Keep timing comparisons on the established host. Use approved aggregate telemetry when available to check whether the production outcome matches the estimate.
5. Report baseline, candidate result, sample size, trade-off and the smallest supported change. Mark unavailable billing, traffic or latency evidence explicitly. Prefer a baseline-only finding when evidence cannot justify a new service or higher spend.

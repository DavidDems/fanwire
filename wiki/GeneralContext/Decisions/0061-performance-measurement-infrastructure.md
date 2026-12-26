---
type: decision
---

# 0061 - Performance is measured by traced local runs, and judged by files agents cannot edit

Decision: 2026-12-26. The human chose items 6, 7 and 8. The rest is the design they approved with them. Extends [0029](0029-performance-test-design.md), whose load test and advisory job stay as they are.

## Context

The load test says that an endpoint is slow, not why. Nothing records a trace, a query count per request, a browser journey or a history, so a future session has to rebuild the evidence before it can fix anything. OpenTelemetry is switched off in the app because opentelemetry-api 1.46.0 once failed every request (`backend/tests/test_main_telemetry.py`). API Gateway HTTP APIs have no X-Ray tracing, and [0051](0051-track50-completion-and-overnight-authority.md) item 4 allows no added AWS spend.

## Choice

1. **`perf/` is the one home.** No second tree. Analysis is standard-library Python and its configuration is JSON, so it runs with no install.
2. **Tracing exists only in local runs.** It needs `ENVIRONMENT=perf` and `PERF_TRACE_DIR`, and fails closed on the second without the first. The OpenTelemetry SDK is a dev dependency, so the Lambda image does not carry it. The provider is passed to FastAPI explicitly and no global provider is set. An infra test proves no deployed function sets either variable.
3. **Spans carry an allowlist of attributes.** Method, route template, status, function name, and a statement's normalised text and fingerprint. Never a query string, a header, a path with ids, a statement parameter or an exception message. FastAPI records the raw path and query by default, so the exporter drops everything not listed.
4. **The browser is driven from outside.** `playwright-core` runs the production build and adds the trace header itself, so the app gains no code and no bundle bytes. React per-component time is reported as uninstrumented.
5. **Every reported value names its kind**: measured, derived, estimated, uninstrumented or uncorrelated. Browser and backend clocks differ, so a backend span's position inside a browser request is estimated; its duration is measured. Percentiles of components are never added up: a waterfall is one real trace.
6. **No production tracing for now.** It would add cold-start time and usage charges. Production evidence stays the existing logs, read by the human from a runbook.
7. **Generated reports live on a `perf-data` branch**, written by one workflow that can write nothing else, like the `metrics` branch. Raw traces are CI artifacts kept 14 days. Neither is ever committed to `main`.
8. **From the CI phase, merges block on repeatable counts only**: SQL statements per request, response bytes and bundle size. Timings warn. A timing may become a blocking check only after its noise has been measured, in a new decision.
9. **Agents cannot edit the yardstick.** Budgets, scenarios, approved baselines and the k6 workload are denied to every role in `.ai/policy.json` and owned in CODEOWNERS. Tests of the tooling belong to the test role. Baselines are proposed by a run and approved by a Director pull request, never overwritten by a run.
10. **Measured facts and opinions stay apart.** The bottleneck ranking is computed from evidence alone. A session's notes on a bottleneck are a separate file keyed by its id.

## Consequences

- A local trace shows application and database work. It cannot show CloudFront, API Gateway, Lambda cold starts or RDS latency, and each report says so.
- `postgres-perf` preloads `pg_stat_statements` and turns on `track_io_timing`. A machine's stored `load` baseline predates that, so it is deleted and retaken once.
- An optimisation that needs a budget, scenario or baseline changed takes two pull requests, the Director's first.
- No optimisation loop runs by itself. A human starts each optimisation unit.

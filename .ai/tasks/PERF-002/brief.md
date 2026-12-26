# PERF-002: backend tracing for local runs

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Notes

- FastAPI (0.165) already creates the server span and spans for dependencies, the endpoint, serialisation and background tasks, reads `traceparent`, and takes a `tracer_provider` in its `telemetry` argument. Use that; write no middleware.
- It also records `url.path` and `url.query`, so search text would leak. Filter once, in the exporter, by allowlist.
- One module, `app.perf_tracing`, owns all of it. `app.main` asks it for the `telemetry` argument, and the session factory asks it to instrument the engine. Both calls do nothing when tracing is off, and the SDK import is inside the switched-on path, since the Lambda image does not have the SDK.
- `app.main` runs before `Settings` exists, so the module reads the two variables from the environment itself, as `app.cold_start` does with its one.
- SQLAlchemy has no event before a pool checkout. A `QueuePool` subclass that times `connect()` is one way to see the wait.
- Sync endpoints run in a worker thread with the context copied, so the current span is the right parent there. Prove it in a test through a real route.
- The process may be killed at the end of a run, so write each span as it finishes. Overhead is measured, not assumed.

Read first: `perf/README.md` and `wiki/GeneralContext/Decisions/0061-performance-measurement-infrastructure.md`.

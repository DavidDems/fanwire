# PERF-004: the scenario runner

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Notes

- Reuse what `perf/run.ps1` already does (mint tokens, bring up `postgres-perf` and `backend-perf`, wait, seed, tear down). Move the shared part into `perf/stack.ps1`, which both scripts dot-source, and keep what `perf/run.ps1` does unchanged.
- The scenario files themselves are the Director's (`perf/scenarios/`). Tests use fixtures under `perf/tests/`.
- Start with the open question: does a minted perf token in the Cognito client's storage give a signed-in page? The client reads its tokens from storage and calls no Cognito endpoint while they are valid. If that fails, report it and keep signed-in journeys as `api` scenarios.
- Turn tracing on with `PERF_TRACE_DIR=/var/task/perf-traces`; docker-compose.yml passes it through and mounts perf/results/traces. Clear that directory's own span files before a run.
- A page keeps loading after its main content. `complete_when` is a visible selector or a finished request, never a fixed sleep.

Read first: `perf/README.md` and `wiki/GeneralContext/Decisions/0061-performance-measurement-infrastructure.md`.

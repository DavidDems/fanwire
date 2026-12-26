# PERF-004: the scenario runner

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Notes

- Reuse what `perf/run.ps1` already does (mint tokens, bring up `postgres-perf` and `backend-perf`, wait, seed, tear down). Move the shared part into `perf/stack.ps1`, which both scripts dot-source, and keep what `perf/run.ps1` does unchanged.
- The scenario files themselves are the Director's (`perf/scenarios/`). Tests use fixtures under `perf/tests/`.
- Signed-in pages work, proven on 2026-12-26: build with any `VITE_COGNITO_USER_POOL_ID` and client id, then set `CognitoIdentityServiceProvider.<client id>.LastAuthUser` and, under `.<user>.`, `idToken`, `accessToken` (the minted ID token serves for both), `refreshToken` (any text) and `clockDrift` (`0`) in localStorage before the page loads. No request leaves localhost.
- `vite preview` proxies `/api` like the dev server and takes the backend's port from `BACKEND_DEV_PORT`.
- Seed with seed_perf.py, then generate_scale_fixture.py `--seasons 5` (players and box scores, 14 s).
- The home feed asks for its second page by itself soon after the first, and its order is random on every load.
- Trace into a directory inside the container and copy it out: through Docker Desktop's mount on Windows the file writes add 10 to 20 ms to a request with many statements, inside the container about 5 ms.
- A page keeps loading after its main content. `complete_when` is a visible selector or a finished request, never a fixed sleep.

Read first: `perf/README.md` and `wiki/GeneralContext/Decisions/0061-performance-measurement-infrastructure.md`.

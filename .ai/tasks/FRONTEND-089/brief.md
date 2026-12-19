# FRONTEND-089: preload the auth chunk's imports

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

FRONTEND-085 (PR #375) preloads the `CognitoAuthService` chunk, and on the deployed site it now downloads beside the entry (0.70 to 1.75 s on the throttled warm load, from 2.44 to 3.17 s before). But `/api/feed` still starts at 3.15 to 3.41 s, no earlier than before. That chunk statically imports a 450-byte chunk holding `AuthError` (`src/auth/AuthService.ts`), which Rolldown splits out because several lazy chunks share it. The browser finds it only when the auth module runs, at about 2.5 s, and fetches it for one more round trip (about 0.58 s) before any API call.

## Notes

- Extend FRONTEND-085's plugin in `vite.config.ts`: follow the auth chunk's `imports` transitively (static only, never `dynamicImports`), and add a preload for each chunk `index.html` doesn't already preload. Don't hard-code `AuthService`: a later split must stay covered.
- The test change is to `auth-preload.test.ts`'s "adds no other modulepreload" case: the expected set becomes the entry closure's non-entry chunks plus the auth chunk's static closure, each once.

# FRONTEND-085: preload the auth chunk

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Brief 55's diagnosis (2026-12-18, on a throttled phone profile). `DeferredAuthService` starts loading `CognitoAuthService` in its constructor, but the browser only learns about that chunk once the 127 KB entry script has downloaded and run: on a warm load the entry finishes at about 2.1 s, then the 26 KB auth chunk takes until about 3.0 s, and every API call waits for the session check. A `modulepreload` link lets it download beside the entry.

## Notes

- Don't turn the dynamic import into a static one: that would put the Cognito SDK back in the entry closure that ADR 0041's cap counts (FRONTEND-051).
- Vite knows the chunk's hashed name only at build time; inject the link from the build (a small plugin's `transformIndexHtml` with the bundle, or `build.modulePreload.resolveDependencies`), never a hard-coded name.
- The test reads the build output, as the bundle budget tests do.

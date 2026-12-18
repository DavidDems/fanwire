# FRONTEND-086: the home page's load order

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

ADR 0057 items 1–3, 7, 9, 10 and 12. On a cold Lambda, each concurrent request starts its own cold authorizer and Api container (brief 55's diagnosis: the signed-in cold load sent `/feed`, `/predictions/model` and `/users/me` at once and each waited 6.3–6.5 s). On every load, each card waits for its pictures before it paints. The order puts the text first and the heavy reads behind it.

**The human's answer to ADR 0057 item 7 (2026-12-18):** the feed's first batch starts beside the profile, not after it. The feed needs only the token. Serial would cost one round trip on every load (0.56 s on the phone profile). The other stages stay serial.

## Notes

- The predictions availability read stays in stage 1: the shell's nav shows or hides Rankings by it, and deferring it would shift the nav.
- Gate the render of a lazy component, not just its query: a lazy chunk is fetched when it first renders.
- `invalidateQueries` on an infinite query refetches every loaded page with its old cursor; reset it instead.
- The images belong to stage 3: the card's media frame mounts with the text, and the `img` request starts when stage 3 opens.
- Parallel containers flake `frontend-test`; rerun it alone before calling a failure real.
- The design note in brief 55 (one `useLoadStage(n)` hook over a small context holding the settled stages and the 3 s timer) is a starting point, not a requirement.

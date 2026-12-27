---
type: reference
---

# Cold-start home load: baseline and causes

The measured baseline for [ADR 0057](../Decisions/0057-cold-start-load-order.md) (F23, [ADR 0052](../Decisions/0052-ui-review-verdicts.md) item 4) and what causes it. Brief 55 deliverable 1; deliverable 6 repeats these measurements on the same profile and records the after column here.

## How it was measured

- **Site:** `https://fanwire.daviddems.com/`, revision `3b2ce54` live, 2026-12-18.
- **Client:** Playwright `playwright-core` 1.65.1 driving Chromium build 1255, headless, on a Lenovo 21CSS09R00 (Intel i5-1145G7, 7.7 GB RAM, Windows 11).
- **Profile:** 412 × 823 viewport at 1.75 device pixel ratio, mobile and touch, an Android Chrome user agent. Lighthouse's mobile "devtools" throttling through CDP: 562.5 ms round trip, 1,474.56 kbps down, 607.5 kbps up, CPU slowed 4×.
- **Each run** is a new browser context (empty cache). A cold run follows at least 15 idle minutes on the Api function, checked in its log group's `REPORT` lines; every cold run started new containers (`Init Duration` present). A warm run follows within a minute.
- **Signed in:** the human signed in once in a headed window; the saved storage state was reused. Nobody's password passed through the script.
- **Telemetry:** the two functions' log groups, read with `filter-log-events` (free), 30 days back.

## Results

Times are milliseconds from navigation start. "First card" is when the feed's first `li` paints; LCP is the largest contentful paint.

| Run | HTML first byte | API calls start | `/api/feed` first byte | First card | LCP | CLS |
|---|---:|---:|---:|---:|---:|---:|
| Guest cold (idle 111 min) | 4,454 | 7,002 | 6,180 | 13,320 | 16,480 | 0.023 |
| Guest cold (idle 16 min) | 4,408 | 7,022 | 5,937 | 13,194 | 16,384 | 0.023 |
| Guest warm (×3) | 617–632 | 3,087–3,191 | 564 | 3,791–3,866 | 6,900–7,004 | 0.023 |
| Signed-in cold (idle 20 min) | 5,404 | 7,902 | 6,472 | 14,431 | 17,476 | 0.027 |
| Signed-in warm (×2) | 621–623 | 3,083–3,158 | 564 | 3,737–3,939 | 6,844–6,980 | 0.027 |

The LCP element is always a feed image (`/media/7/public.jpg`). A warm API call answers in one throttled round trip (564 ms), so warm server time is negligible.

**The first load's requests.** HTML, then 11 JavaScript and CSS files (179,045 bytes transferred, entry `index-*.js` 126,639), then the `CognitoAuthService` chunk (25,911), then the API calls, then the card images (3 files, 443,350 bytes; the LCP image is 269,013 bytes, the original upload). A guest makes `GET /feed` and `GET /predictions/model` at once. A signed-in viewer adds `GET /users/me` at the same moment, and `GET /notifications` after `/users/me` settles.

## Causes, one at a time

ADR 0057 item 13 listed candidates. What the data says:

1. **The origin-verify authorizer: a cold start nobody had listed.** Every API call passes API Gateway's Lambda authorizer (`OriginVerifyAuthorizer`, 128 MB, cache 5 minutes). Its first call after a cold start builds a boto3 client and reads its secret inside the handler. Over 30 days, 515 cold invocations: init p50 329 ms, then the first call itself p50 2,026 ms, p95 2,299 ms. The function's own init imports boto3 in about 0.3 s, so the 2 s is the handler doing that setup with 1/14 of a vCPU.
2. **The Api function's cold start.** 574 cold invocations in 30 days: init p50 1,711 ms (p95 3,462), then the first request p50 1,618 ms (p95 2,174). Init is the imports: about 1.2 s in the backend container locally, chiefly FastAPI 279 ms, SQLAlchemy 138 ms, boto3 122 ms and `app.events.routes` 679 ms cumulative. The first request does the setup lazily: the database secret from Secrets Manager through the NAT instance, the engine and its first connection, and for a signed-in caller the Cognito key set (JWKS) over the internet.
3. **Concurrency multiplies cold starts.** Each request that arrives while no container is free starts its own pair of authorizer and Api containers. The signed-in cold run at 22:13 UTC started three of each; a load at 19:32 UTC started four. Each pair costs about 0.3 + 2.0 + 1.6 + 1.8 s in series, which is the 6.2–6.5 s first byte.
4. **Bundle size and request count are not the cold cause** but set the warm floor. The entry script arrives at about 2.1 s warm, and the auth chunk is only discovered when the entry runs, so it is a second serial round trip (2.3 → 3.0 s) before any API call can start.
5. **Images set the LCP.** The card renders `s3_key_public`, the original upload: 269 KB for a 412 px card. The thumbnail is 200 px on its long edge, too small for 720 device pixels. On this profile the image alone takes 2.9 s after the feed answers.
6. **The 3.7 s before the cold HTML's DNS lookup is the measuring machine.** In the cold runs `domainLookupStart` comes 3.7 s after `fetchStart`, and the server answers in one round trip. That gap is not the site; it is excluded from the causes and kept in the table so the after column is measured the same way. The 1 s DNS lookup in the signed-in cold run is real for a first visit.

**Since 2026-12-27 a guest's `GET /feed` does not wait for the entry**: a script in `index.html` sends it, so it overlaps with the bundle's download, and with a cold start when there is one. The auth chunk's preload (rank 4) is now only for a visitor with a stored session ([0x08b](../../CodeContext/Modules/0x08b-frontend-auth.md)).

## Fixes, ranked

Savings are estimates on this profile, per cold load unless marked; each unit measures its own.

| Rank | Fix | Expected saving | AWS cost | Status |
|---|---|---|---|---|
| 1 | Authorizer reads its secret at load, not on its first call | ~1.7 s per cold call | none | spec'd (INFRA-013) |
| 2 | Api does the secret, engine connection, JWKS and client setup at load | ~1 s per cold call | none | spec'd (INFRA-014) |
| 3 | Load order: feed and profile together, then serial stages (ADR 0057 item 1, the human's 2026-12-18 answer) | one cold pair per visit instead of three or four; first card stops waiting on images | none | spec'd (FRONTEND-086, with FEED-005) |
| 4 | `modulepreload` for the auth chunk | ~0.8 s, warm and cold | none | spec'd (FRONTEND-085) |
| 5 | A medium image variant (about 800 px) for feed cards, reprocessing existing uploads | ~2 s on LCP, warm and cold | small: one more S3 object per image and a one-off reprocessing run | owner's option |
| 6 | Api 1,024 MB and authorizer 256 MB | roughly halves both cold starts' CPU-bound parts | about double the cost per millisecond, offset by shorter runs | owner's option |
| 7 | Authorizer cache of 1 hour instead of 5 minutes | removes the authorizer from visits within the hour | none, but a rotated origin secret stays accepted for up to an hour unless the cache is reset | done 2026-12-27 |
| 8 | Check the origin header in the Api instead of an authorizer | removes the authorizer chain entirely | none, but direct `execute-api` calls would then invoke the Api function | owner's option |
| — | Provisioned concurrency or a proxy | removes cold starts | ongoing monthly charge | excluded by ADR 0051 item 4 |

**The 2.5 s target on this profile.** The warm floor is HTML (0.6 s), the entry script (to 2.1 s) and one API round trip; with ranks 3 and 4 the first text card lands near 2.9 s warm, and the image about 1 s after it with rank 5 or 3 s after it without. So 2.5 s is not reachable on this profile with these fixes alone; the next costs are the entry script's size and the feed's round trip. Deliverable 6 records how close the fixes come, and the human decides then whether F23 closes against this profile or a faster one.

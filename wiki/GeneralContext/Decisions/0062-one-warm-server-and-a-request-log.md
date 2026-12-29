---
type: decision
---

# 0062 - One warm Api container, a log line per request, and no API docs in production

Decision: 2026-12-29, the owner. Amends [0051](0051-track50-completion-and-overnight-authority.md) items 3, 4 and 5 for the two costs below, and nothing else in it.

## Context

Traffic is low, so 13 of the 60 Api calls after the deploys of 27 December started a container, about 2 seconds each. Some first requests took 0.9 to 1.4 s with no way to tell which: API Gateway sends every address through one catch-all route, and its log recorded no time. Building the schema document took 1.6 s on its first call, and anyone could ask for it.

## Choice

1. **One Api container is kept warm** by a scheduled `GET /health` every five minutes (`ApiKeepWarmSchedule`). About 8,640 calls a month, estimated under USD 0.01.
2. **Every API request leaves two log lines**, joined by `request_id`. The app's has the method, route template, status and its own time (`app.request_log`); the gateway's has the status, the whole time, Lambda's time and the size. Neither has an address, a path with ids, a query, a header or a user, so the caller address that the gateway recorded until now is gone. Both stay in their existing log groups for one month: no identifier is in them, and the group's older lines keep their retention.
3. **`/docs`, `/redoc` and `/openapi.json` exist only with `ENVIRONMENT=development`**, which a deployed function refuses.

## Consequences

- One warm container answers one request at a time. A page that sends three at once can still start two more. Item 2 shows how often; keeping more warm is a new decision.
- The scheduled call is not a visitor: the request log leaves `/health` out, but Lambda's own `REPORT` lines count it, so a cold share taken from them is no longer the visitors' share.
- A failed scheduled call raises the Api's error alarm.

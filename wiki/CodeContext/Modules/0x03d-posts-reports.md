---
type: reference
---

# 0x03d — Posts: Report

**Agent-facing.** Part of [[0x03-posts]] (index: module scope, the facade, moderation chain and event bus).

## Report
The **only** reporting-related table for v1, per [[wiki/GeneralContext/Architecture/business-rules|Projects]]'s closing line ("no moderation or reporting for now, only a reported flag on posts with a table for all reported cases"). No justification text field, no status/workflow field — see [[0x00-architecture]] for the broader "moderation chain not built for v1" statement.

**Schema**
- `id` — PK.
- `post_id` — FK → `posts.Post`.
- `reporter_id` — FK → `users.User`.
- `created_at` — timestamptz.
- Unique constraint on `(post_id, reporter_id)` — one report per user per post; re-submitting is a no-op, not a duplicate row.
- Index `ix_reports_reporter_id_created_at` on `(reporter_id, created_at)` — the report rate limit's count (below); the unique constraint leads with `post_id`, so it cannot serve it.
- `Post.reported` ([[0x03a-posts-post]]) is set true on the **first** `Report` row for that post and is never unset — there's no review step for it to be cleared by, by design (no moderation workflow).

**Design principles**
- **Idempotency** — the unique `(post_id, reporter_id)` constraint makes reporting the same post twice safe to retry, matching [[wiki/CodeContext/Standards/design-principles|Design principles]]'s idempotency rule.
- **KISS/YAGNI** — no status enum, no justification field, no assignee/reviewer field: none of that is called for by the current business rule, and adding it would be speculative.

**Pattern tie-in**
- None of Composite/Interpreter/Facade apply. Note explicitly: [[wiki/CodeContext/Standards/gof-patterns|Gang of Four Example]]'s `ReportPostCommand` (with `execute()`/`undo()` for a moderation audit trail) is **not implemented** — there's no moderation flow for it to undo into. `posts/` still publishes `PostReported` on the `PostEventBus` per [[0x00-architecture]]'s connection rule, but for v1 no `moderation/`/`reporting/` subscriber exists to consume it. **Implemented**: `app.posts.service.report_post` (plain function, matching `ReportPostCommand`'s absence — no Command object). Idempotent per the unique constraint above (a repeat `(post_id, reporter_id)` is a no-op, returns `None`, doesn't republish). It publishes `PostReported` on every new, non-duplicate `Report` row — not only the post's very first report — since each new report is itself meaningful (e.g. a future consumer counting report volume), even though `Post.reported` itself only flips once and is never unset.

**AWS mapping** — RDS Postgres, table `reports`.

**Security**
- **Authorization** — `POST /posts/{post_id}/report` allows any authenticated user to report a visible post, including its author; the route has no moderator/admin principal. Anonymous callers receive 401 before a `Report` row, `Post.reported` change or `PostReported` event. A non-duplicate report persists one row, sets `Post.reported`, and publishes one event (`tests/posts/test_routes.py`). The actor and post IDs are SQLAlchemy bind parameters at the database boundary; the route/service flow does not launch a process.
- **Rate limiting** (`POSTS-010`) — a user may file at most `report_rate_limit_per_minute` (5) reports in the last minute and `report_rate_limit_per_hour` (10) in the last hour (`Settings`, `PositiveInt`, overridable from the environment). `app.posts.moderation.ReportCountRateLimiter`, behind the same `RateLimiter` interface as the post limit, counts every `Report` row by `reporter_id` in one statement against the database's `now()`, strict `>` (a report exactly a minute or an hour old no longer counts); `get_report_rate_limiter` wires it from `Settings`, and route tests override it with `FakeRateLimiter`. `report_post` checks it after the 404 and the repeat check, before the insert: a refusal raises `ReportRateLimitExceeded` and `POST /posts/{post_id}/report` answers **429** (declared in OpenAPI), with no `Report` row, `Post.reported` unchanged and no `PostReported`. A repeat report stays 204 and an unknown or deleted post stays 404 even at the limit. Count-then-insert is not atomic, so racing reports can overshoot by a few; no lock is taken. The edge controls (WAF per-IP rule, API stage throttle) still bound it per IP and globally.
- **No moderation workflow, by design** — this is a v1 scope boundary, not an oversight; re-confirm against [[wiki/GeneralContext/Architecture/business-rules|Projects]] before adding any status/review field.

**Concurrent characterization.** `tests/posts/test_report_rate_limit_routes.py` releases 20 same-user requests against distinct posts in disposable PostgreSQL. With dormant lifecycle settings and the complete schema, one sample accepted 5 reports (5/minute, 10/hour); persisted reports, flags and event identities match successes. A fresh target then receives 429 without effects. Complete-schema user-row fencing remains active; this minute-threshold sample does not establish a universal hard bound or measure hour saturation.

**Open decisions**
- No admin/query surface is defined yet for anyone to actually look at accumulated `reports` rows — the table exists per the business rule, but nothing in [[wiki/GeneralContext/Architecture/business-rules|Projects]] or this wiki specifies who reads it or how.

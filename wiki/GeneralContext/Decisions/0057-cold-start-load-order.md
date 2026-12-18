---
type: decision
---

# 0057 - Cold start loads in a fixed order, and navigation pages show skeleton grids

Decision: 2026-12-18. The human gave items 1–6 (the order, the loading visuals, the skeleton pages). Items 7–13 are Director defaults the human may still change. Builds on [0052](0052-ui-review-verdicts.md) item 4 (F23: the cold home load took 7.6 s against a 2.5 s largest-paint target; no cause is known, no added AWS spend, [0051](0051-track50-completion-and-overnight-authority.md) item 4) and on [0056](0056-weighted-random-feed.md).

## Context

The home page asks for the profile, the feed with every post's linked sports data assembled in the same response (`assemble_post_views`), the card images (each card waits for them, `FRONTEND-015`), the notifications, recent games and the picks card, mostly at once. On a cold Lambda each concurrent request can start its own cold container, so the first screen waits on the slowest of them.

## Choice

1. **Load order**, strictly: (1) the user; (2) the first batch of posts, text and author only, no sports data; (3) images and the games and stats linked to those posts; (4) notifications; (5) recent games; (6) recent picks; (7) the rest. A guest skips stage 1.
2. **The feed shows a loading wheel** until its first batch arrives. **Each image and each linked-stats box shows its own loading visual** in a frame that already has its final size, so nothing moves when it arrives.
3. **Stages 4–6 show no loading visual.** Each appears when it is ready, and the lazy rail components are not even imported until their stage opens.
4. **Every navigation page shows a skeleton grid** while its route code or its data is loading: the page's real shape (rows, columns, tabs, table or card grid at the real count and size) in static skeleton blocks, not a status line. Rankings, Stats and Schedule are the named pages; the unit lists every route and fixes each one that today shows only a line.
5. **The skeleton is the page's own, used twice**: as the `Suspense` fallback while the route chunk loads and as the pending state while its data loads, so one skeleton replaces both and nothing flashes between them. The page's heading, tabs and controls render at once; only the data area is skeleton.
6. **Reaching each stage's target is measured, not assumed**: the unit starts with a read-only diagnosis (item 13).
7. **A stage opens when the one before it has settled**, success or failure, or after a 3 s ceiling, so a failed or slow feed never blocks the notifications. Gating is one small module (`enabled` flags on the queries), not a branch in each component. Signed-in order is serial by default as listed; whether starting the feed beside the profile is faster on a cold Lambda is a diagnosis question, not a reorder.
8. **The home feed's first response carries no sports data.** `GET /feed` returns each post's `data_link` (read from the post row) and no `data_link_preview`, and runs no `events/` or `predictions/` query. Previews come from a second read, batched for the whole page, requested once the posts have painted. Profile, history, thread and search keep their inline previews.
9. **This replaces `FRONTEND-015`'s "each card appears whole"** on the home feed: a card paints with its text and a reserved media frame, and the picture loads into the frame. The reserved frame keeps what that rule protected, no layout shift. The home feed's first request asks for 8 posts, later ones for 4 (0056 item 6); drop to 4 if the diagnosis shows 8 costs more than it saves.
10. **The wheel is a new `Spinner` component**, sizes for the feed and for a frame. `layout.md` bans a full-page spinner for guard states, which this is not; under `prefers-reduced-motion` it does not turn ([accessibility](../../CodeContext/FrontendUI/accessibility.md) A8) and shows a static ring beside the visible text "Loading…" in a `role="status"` region (A15).
11. **Stage 7 is route code and intent, not data.** It imports the nav pages' JavaScript when the browser is idle after stage 6, and starts a page's data read on hover or focus of its link. It does not fetch every page's data for every visitor, which would spend Lambda and database time the target does not need.
12. **The rail loses its skeletons.** `RecentGames` and `PicksThisWeek` show nothing while loading (item 3), so their `Skeleton` lines go. The bell is always drawn; only its count arrives.
13. **Diagnosis first, within the rule of no added AWS spend.** A read-only pass reads the existing telemetry and measures a cold and a warm load on a throttled phone profile: Lambda init time and the first request's duration, the sequence and size of the requests and chunks, and the first feed card's paint. Candidate causes to test, not facts: Python import time, the first token check fetching the Cognito key set, the database connection on a cold start, bundle size, request count. If the only fix costs money (provisioned concurrency, a proxy), record the gap and the owner's options instead.

## Consequences

- The first screen is the user and four to eight text cards, with the heaviest reads (previews, images) behind it. The page may feel emptier for a moment while previews load, which the loading visuals make explicit.
- Gating by stage adds up to a few hundred milliseconds to the rail on a warm load, in exchange for fewer concurrent cold containers and an uncontended first paint. The unit proves the trade by measurement and may move a stage if it loses.
- The feed contract gains a previews read; it lands after the sequence units of 0056 touch the same route.

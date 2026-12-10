import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-068: the rail card, the picks_settled row, Share and the pick
 * preview. Measured with this test's build on the finished implementation
 * (Windows; CI's Linux build differs by a few bytes, so each ceiling keeps at
 * least 50 B above the measure, rounded up to the next 100 B).
 *
 * - The entry grows 729 B gzip and 2,394 B raw: the feed (in the entry) gains
 *   the pick preview, which brings `lib/pickState.ts` (its lazy chunk is
 *   gone), and `HomeView` gains the card's lazy import.
 * - `ComposePage` 3,911 → 4,141 B, `NotificationsPage` 1,861 → 2,185 B,
 *   `ProfilePage` 4,626 → 4,807 B (Share), and the shared `periods` chunk
 *   542 → 641 B (the coming Sunday). `ProfilePage` is now declared by
 *   PROFILE-POSTS, which grew it again before this file was folded.
 * - New: `PicksThisWeek` 1,181 B and its CSS 320 B, and the shared
 *   `predictions` (216 B, `api/predictions.ts`) and `rank` (166 B) chunks.
 */
const budget: UnitBudget = {
  unit: "FRONTEND-068",
  entryJsGzipGrowth: 800,
  entryJsRawGrowth: 2500,
  changed: {
    ComposePage: 4300,
    NotificationsPage: 2300,
    periods: 700,
  },
  added: {
    PicksThisWeek: 1300,
    "css:PicksThisWeek.css": 400,
    predictions: 300,
    rank: 300,
  },
  removed: ["pickState"],
};

export default budget;

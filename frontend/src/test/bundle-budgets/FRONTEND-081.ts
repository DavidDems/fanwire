import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-081: the player's "See all" stats page (the human's item 7).
 * Measured with this test's build on the finished implementation (Windows;
 * CI's Linux build differs by a few bytes, so each ceiling keeps at least
 * 50 B above the measure, rounded up to the next 100 B).
 *
 * - The entry grows about 170 B gzip: the route table, which is in the entry,
 *   gains `players/:playerId/stats` and its lazy `import()`.
 * - `PlayerStatsPage` (1,688 B) and `css:PlayerStatsPage.css` (603 B) are the
 *   new page; `PlayerShared` (1,091 B) is the read's gate, the id parse and
 *   the name and percentage helpers both player pages share, so neither
 *   page's chunk pulls in the other.
 * - `PlayerPage` (3,683 → 3,178 B) and `css:PlayerPage.css` (1,234 → 1,283 B)
 *   stay under FRONTEND-073's ceilings, which still hold them.
 */
const budget: UnitBudget = {
  unit: "FRONTEND-081",
  entryJsGzipGrowth: 300,
  entryJsRawGrowth: 800,
  added: {
    PlayerShared: 1200,
    PlayerStatsPage: 1800,
    "css:PlayerStatsPage.css": 700,
  },
};

export default budget;

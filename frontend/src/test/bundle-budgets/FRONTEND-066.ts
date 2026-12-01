import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-066: the lazy Rankings page. Measured with this test's build on
 * the finished implementation, each ceiling rounded up to the next 100 B:
 * `RankingsPage` 3,354 B gzip and `css:RankingsPage.css` 698 B, both new. The
 * leaderboard read, `rank.ts` and `periods.ts` join the predictions chunk
 * shared by the lazy pages, `figures` (1,029 B in the base, now 1,208 B).
 * `routes.tsx`'s lazy adapter grows the entry 278 B raw (66 B gzip, inside
 * tolerance).
 */
const budget: UnitBudget = {
  unit: "FRONTEND-066",
  entryJsRawGrowth: 300,
  changed: {
    figures: 1300,
  },
  added: {
    RankingsPage: 3400,
    "css:RankingsPage.css": 700,
  },
};

export default budget;

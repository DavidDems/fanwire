import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-083: the Fanwire Rating on the site: the lazy `/ratings` page, the
 * player page's rating block, the model record page's method section and the
 * Stats tab bar's Ratings link. Measured with this test's build (Windows; each
 * ceiling keeps at least 50 B above the measure, rounded up to the next 100 B).
 *
 * - Entry: the route table's one lazy import and path (+62 B gzip), and the
 *   Stats tab's extra link is in the lazy StatsPage.
 * - New: `RatingsPage` 1,762 B, its CSS 288 B, `SeasonSelect` 524 B and
 *   `ratings` 615 B.
 * - `ModelRecordPage` 1,907 → 2,548 B (`MethodSection`), `PlayerPage` 3,182 →
 *   3,482 B (`RatingBlock`) and its CSS 1,292 → 1,402 B.
 *
 * `RatingsPage` is gone and `ModelRecordPage` rewritten: both are declared in
 * `RATINGS-UI.ts` now, since two unfolded files may not declare one output.
 * `PlayerPage` is in `RATINGS-TWEAKS.ts` for the same reason.
 */
const budget: UnitBudget = {
  unit: "FRONTEND-083",
  entryJsGzipGrowth: 150,
  entryJsRawGrowth: 400,
  entryCssGzipGrowth: 50,
  changed: {
    "css:PlayerPage.css": 1500,
  },
  added: {
    // The season picker, shared by the Stats and Ratings pages, is now its
    // own chunk; `api/ratings.ts` is shared by the player page, the model
    // record page and the stats navigator.
    SeasonSelect: 600,
    ratings: 700,
  },
};

export default budget;

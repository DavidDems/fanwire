import type { UnitBudget } from "../bundle-budget";

/**
 * RATINGS-TWEAKS: the player page's rating block lists five seasons, with
 * "Show all" in a small dialog and the "i" beside its heading; the
 * leaderboards lose the provisional checkbox. Measured with this test's build
 * (Windows; each ceiling keeps at least 50 B above the measure, rounded up to
 * the next 100 B).
 *
 * - Entry gzip 148,619 B against a ceiling of 148,578 B, raw 474,173 B against
 *   474,067 B: `Dialog`, which is in the entry, gains its `sm` size.
 * - `PlayerPage` 3,482 → 3,759 B.
 * - New: `RatingHeading` 736 B and its CSS 395 B, moved out of `PlayersTab`,
 *   which the player page now shares it with.
 * - `SegmentedTabs` 712 → 629 B and its CSS 443 → 374 B: `end` is gone.
 */
const budget: UnitBudget = {
  unit: "RATINGS-TWEAKS",
  entryJsGzipGrowth: 100,
  entryJsRawGrowth: 200,
  changed: {
    PlayerPage: 3900,
    SegmentedTabs: 700,
    "css:SegmentedTabs.css": 500,
  },
  added: {
    RatingHeading: 800,
    "css:RatingHeading.css": 500,
  },
};

export default budget;

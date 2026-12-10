import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-073: the player page as the human specified it (2026-12-09, item
 * 7) and F2's list-form result rows. Measured with this test's build on the
 * finished implementation against the same tree without it (Windows; CI's
 * Linux build differs by a few bytes, so each ceiling keeps at least 50 B
 * above the measure, rounded up to the next 100 B).
 *
 * - `PlayerPage` 3,811 → 3,683 B: the chart, tables and game log go; the
 *   season card, next game, Stats table and recent cards come in.
 * - `css:PlayerPage.css` 879 → 1,234 B: the cards' grid, the width split and
 *   the season figures replace the chart's rules.
 * - `StatsNav.module` 504 → 967 B and `css:StatsNav.css` 1,966 → 2,130 B:
 *   `StatRow`'s list form, which the result rows use; the bundler now puts
 *   `StatsNavigator.css` in `StatsNav.css` (so that output is removed).
 * - `StatsNavigator` 4,399 → 4,251 B.
 * - `periods` is gone: its remaining code shares a chunk with `rank`
 *   (166 → 597 B), and the Eastern-date helpers are their own lazy `season`
 *   chunk (417 B) from `lib/season`.
 * - The entry is unchanged within tolerance: `lib/season` stays lazy.
 */
const budget: UnitBudget = {
  unit: "FRONTEND-073",
  changed: {
    PlayerPage: 3800,
    "css:PlayerPage.css": 1300,
    "StatsNav.module": 1100,
    StatsNavigator: 4400,
    "css:StatsNav.css": 2200,
    rank: 700,
  },
  added: {
    season: 500,
  },
  removed: ["periods", "css:StatsNavigator.css"],
};

export default budget;

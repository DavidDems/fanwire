import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-074: the game page's box score in the human's columns (item 6)
 * and the forecast without its visible label (F19). Measured with this
 * test's build on the finished implementation (Windows; CI's Linux build
 * differs by a few bytes, so each ceiling keeps at least 50 B above the
 * measure, rounded up to the next 100 B).
 *
 * - `StatRow` (474 B) and `css:StatRow.css` (494 B) are new outputs: the
 *   box score now uses `StatRow` too, so the bundler splits it out of
 *   `StatsNav.module` (967 → 600 B) and `css:StatsNav.css` (2,130 → 1,943 B),
 *   which stay under FRONTEND-073's ceilings.
 * - `css:GamePage.css` 866 → 951 B: the width split, the Percentages row and
 *   the Post link's own target.
 * - `GamePage` (4,276 B), `Forecast.module` (170 B) and `css:Forecast.css`
 *   (458 B) stay under the base ceilings.
 */
const budget: UnitBudget = {
  unit: "FRONTEND-074",
  changed: {
    "css:GamePage.css": 1100,
  },
  added: {
    StatRow: 600,
    "css:StatRow.css": 600,
  },
};

export default budget;

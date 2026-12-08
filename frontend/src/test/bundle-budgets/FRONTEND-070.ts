import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-070: Stats › Seasons, the shared row and the expand control (UI
 * review F2 to F6). Measured with a production build of the finished
 * implementation against the same tree without it (Windows; CI's Linux build
 * differs by a few bytes, so each ceiling keeps at least 50 B above the
 * measure, rounded up to the next 100 B).
 *
 * - The entry moves 17 B gzip and 43 B raw (chunk names it imports), and its
 *   CSS not at all: inside the tolerance, so nothing is declared for it.
 * - `StatRow.module.css` is a new lazy stylesheet, `css:StatsNavigator.css`,
 *   265 B. `StatRow` and `ExpandToggle` themselves land in the
 *   `StatsNavigator` chunk.
 * - `StatsNavigator` 3,867 → 4,369 B: the shared row, the toggle and the
 *   chart's label column. Declared here now that FRONTEND-069 is folded into
 *   the base (#300). `css:StatsNav.css` 1,814 → 1,853 B and
 *   `StatsNav.module` 498 → 516 B are inside the tolerance, and
 *   `ComposePage` 4,148 → 4,157 B inside FRONTEND-068's 4,300. `SeasonsTab`
 *   and `StatsPicker` do not change.
 */
const budget: UnitBudget = {
  unit: "FRONTEND-070",
  changed: {
    StatsNavigator: 4500,
  },
  added: {
    "css:StatsNavigator.css": 400,
  },
};

export default budget;

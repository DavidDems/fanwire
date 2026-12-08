import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-071: Stats › Records, Historical (UI review F7 to F10). Measured
 * with this test's build on the finished implementation (Windows; CI's Linux
 * build differs by a few bytes, so each ceiling keeps at least 50 B above the
 * measure, rounded up to the next 100 B).
 *
 * - `RecordsTab` 5,969 → 6,252 B: the holder-only Top records card, the
 *   record level's stat rows and "Show all N", and the bars' new order.
 * - `css:StatsNav.css` 1,814 → 1,934 B: `.cardsOne`, `.holderValue`, the
 *   record table's holder cell and `.rowLine`.
 * - `StatsNavigator` (`StatRow`'s `lead` and `linked`) stays inside
 *   FRONTEND-070's 4,500, so it is not declared again. The entry does not
 *   move past the tolerance.
 */
const budget: UnitBudget = {
  unit: "FRONTEND-071",
  changed: {
    RecordsTab: 6400,
    "css:StatsNav.css": 2000,
  },
};

export default budget;

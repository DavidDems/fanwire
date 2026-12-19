import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-082: older seasons on the stats pages. The rating column's one rule
 * (`stats-nav/ratings.ts`) and the team level's era name (the team season's own
 * identity ahead of the cached teams list) grow the lazy `StatsNavigator`
 * chunk. Measured by CI's build (Linux; each ceiling keeps at least 50 B above
 * the measure, rounded up to the next 100 B).
 *
 * - `StatsNavigator` 4,249 → 4,356 B (+107, past the 100 B tolerance).
 */
const budget: UnitBudget = {
  unit: "FRONTEND-082",
  changed: {
    StatsNavigator: 4500,
  },
};

export default budget;

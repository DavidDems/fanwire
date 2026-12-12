import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-078: the feed's previews and the post card's hover (F24, F25).
 * Measured with this test's build on the finished implementation (Windows;
 * CI's Linux build differs by a few bytes, so each ceiling keeps at least
 * 50 B above the measure, rounded up to the next 100 B).
 *
 * - The entry stays within its tolerance: the previews lose four figures and
 *   their shooting formatters, and gain the box link and hover rules.
 * - `PeriodScores` (497 B) is gone: the game preview has no period table.
 * - `SchedulePage` 4,017 → 3,897 B: no source change; a shared chunk moved
 *   once `PeriodScores` left the graph.
 */
const budget: UnitBudget = {
  unit: "FRONTEND-078",
  changed: {
    SchedulePage: 4000,
  },
  removed: ["PeriodScores"],
};

export default budget;

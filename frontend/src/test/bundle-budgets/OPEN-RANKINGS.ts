import type { UnitBudget } from "../bundle-budget";

/**
 * OPEN-RANKINGS (ADR 0060): the Rankings page loses its minimum line and the
 * "to qualify" and "verify your email" notes, and gains the model's record on
 * Beat the model. Measured with this test's build (Linux container; the
 * ceiling keeps at least 50 B above the measure, rounded up to the next
 * 100 B).
 *
 * - `RankingsPage` 2,980 → 2,846 B.
 */
const budget: UnitBudget = {
  unit: "OPEN-RANKINGS",
  changed: {
    RankingsPage: 2900,
  },
};

export default budget;

import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-075: the Schedule's community line names its count (F20).
 * Measured with this test's build on the finished implementation (Windows;
 * CI's Linux build differs by a few bytes, so the ceiling keeps at least
 * 50 B above the measure, rounded up to the next 100 B).
 *
 * - `figures` 286 → 489 B: `communityText`, the line's words, moves there
 *   from `PickControl` and gains the count and the under-10 forms.
 * - `SchedulePage` 3,982 → 3,920 B stays under its base ceiling.
 */
const budget: UnitBudget = {
  unit: "FRONTEND-075",
  changed: {
    figures: 600,
  },
};

export default budget;

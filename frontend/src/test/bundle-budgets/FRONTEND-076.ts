import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-076: an empty Points board shows the empty state and the model's
 * sentence instead of a lone ghost row (F21). Measured with this test's
 * build on the finished implementation: `RankingsPage` 2,996 → 3,000 B and
 * `css:RankingsPage.css` 702 → 707 B, both within the 100-byte tolerance of
 * the base ceilings, so this unit declares nothing beyond its name.
 */
const budget: UnitBudget = {
  unit: "FRONTEND-076",
};

export default budget;

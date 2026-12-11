import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-079: players on Search (F26). Measured with this test's build on
 * the finished implementation: every output moves by less than the test's
 * tolerance. The Players section is in the entry (Search is), within its
 * ceiling; the player search and its rows load from the existing
 * `PlayerResults` chunk, so no lazy output is added.
 */
const budget: UnitBudget = {
  unit: "FRONTEND-079",
};

export default budget;

import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-084: the home feed on ADR 0056's sequence. The feed page is in the
 * entry, so its cursor paging, dedupe, end card, scroll sentinel and the
 * no-reshuffle refresh helper grow the entry. Measured with this test's build
 * on the finished implementation (Windows; each ceiling keeps at least 50 B
 * above the measure, rounded up to the next 100 B).
 *
 * - Entry JS gzip 148,192 B against the base ceiling 147,828 B (+364); raw
 *   473,405 B against 472,367 B (+1,038).
 * - Entry CSS gzip +9 B for the `.next` row that holds the sentinel and Load
 *   more (on top of the known Windows-only entry-CSS drift on main).
 */
const budget: UnitBudget = {
  unit: "FRONTEND-084",
  entryJsGzipGrowth: 500,
  entryJsRawGrowth: 1100,
  entryCssGzipGrowth: 100,
};

export default budget;

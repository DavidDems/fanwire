import type { UnitBudget } from "../bundle-budget";

/**
 * RATINGS-UI (ADR 0059): the Fanwire Rating's leaderboards move from their own
 * page into the Players tab, and the model page becomes the human's short text,
 * this season's record and the formulas. Measured with this test's build
 * (Windows; each ceiling keeps at least 50 B above the measure, rounded up to
 * the next 100 B).
 *
 * - Entry raw +87 B over the units before it: the `info` icon, which sits in
 *   the shared icon module, and the `/ratings` redirect.
 * - `PlayersTab` 604 → 2,443 B: it holds the old `RatingsPage` chunk (1,762 B),
 *   which is gone, and the info heading. Its stylesheet, 586 B, is theirs.
 * - `ModelRecordPage` 2,548 → 4,001 B: nine formulas in MathML, drawn by the
 *   browser, so no formula library is loaded. Its CSS 721 → 867 B: the bars and the formulas.
 */
const budget: UnitBudget = {
  unit: "RATINGS-UI",
  entryJsGzipGrowth: 100,
  entryJsRawGrowth: 200,
  changed: {
    ModelRecordPage: 4100,
    PlayersTab: 2500,
    "css:ModelRecordPage.css": 1000,
  },
  added: {
    "css:PlayersTab.css": 700,
  },
};

export default budget;

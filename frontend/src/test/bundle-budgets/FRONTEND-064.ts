import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-064: the pick control in the Schedule page's upcoming card,
 * measured with this test's build on the finished implementation, each
 * ceiling rounded up to the next 100 B. `PickControl.tsx` lands in the
 * `SchedulePage` chunk (2,716 B in the base, now 4,070 B gzip) and its
 * stylesheet in the page's CSS (558 B to 999 B). The community split's
 * rounding joins the shared `figures` chunk (683 B in the base, now
 * 1,031 B). Nothing is added and the entry is unchanged.
 */
const budget: UnitBudget = {
  unit: "FRONTEND-064",
  changed: {
    SchedulePage: 4100,
    "css:SchedulePage.css": 1000,
    figures: 1100,
  },
};

export default budget;

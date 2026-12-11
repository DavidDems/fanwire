import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-077: the model page (F22). Measured with this test's build on the
 * finished implementation (Windows; CI's Linux build differs by a few bytes,
 * so each ceiling keeps at least 50 B above the measure, rounded up to the
 * next 100 B).
 *
 * - `ModelRecordPage` 1,885 → 1,924 B: the plain-figure lead sentences and
 *   the Details disclosure, less the calibration table's fourth column.
 * - `css:ModelRecordPage.css` 518 → 720 B: the Details summary's target,
 *   marker, hover and focus ring.
 */
const budget: UnitBudget = {
  unit: "FRONTEND-077",
  changed: {
    ModelRecordPage: 2000,
    "css:ModelRecordPage.css": 800,
  },
};

export default budget;

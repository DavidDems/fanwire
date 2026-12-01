import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-063: the record page at /predictions/model, lazy. Its chunk and
 * stylesheet are new. A third lazy page now imports the predictions reads and
 * figures, so Rolldown moves `api.ts` and `figures.ts` out of FRONTEND-062's
 * `Forecast.module` chunk (768 B to 184 B, inside that unit's ceiling) into a
 * new shared chunk named after `figures.ts`. (Named `format.ts` it collided
 * with `lib/format.ts`'s chunk, which "gives every lazy output its own name"
 * forbids, so the module was renamed.) Measured with a production build on
 * the finished implementation, each ceiling rounded up to the next 100 B:
 * `ModelRecordPage` 1,866 B gzip, `css:ModelRecordPage.css` 515 B, `figures`
 * 683 B. The route's lazy adapter grows the entry inside tolerance.
 */
const budget: UnitBudget = {
  unit: "FRONTEND-063",
  added: {
    ModelRecordPage: 1900,
    "css:ModelRecordPage.css": 600,
    figures: 700,
  },
};

export default budget;

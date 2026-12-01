import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-067: your picks and the record line on the profile. Measured with
 * this test's build on the finished implementation, each ceiling rounded up to
 * the next 100 B. `ProfilePage` grows from 3,239 B to 4,624 B gzip and its CSS
 * from 799 B to 1,039 B. With the profile now importing the predictions reads,
 * `periods.ts` and `lib/pickState.ts`, Rolldown splits the lazy pages' shared
 * predictions code by importer set: new shared chunks `api` (1,168 B),
 * `periods` (542 B) and `pickState` (355 B), while `figures` shrinks from
 * 1,208 B to 286 B and `RankingsPage` from 3,354 B to 2,997 B (3,003 B on CI's Linux build). The entry grows
 * 132 B raw (50 B gzip, inside tolerance).
 */
const budget: UnitBudget = {
  unit: "FRONTEND-067",
  entryJsRawGrowth: 200,
  changed: {
    ProfilePage: 4700,
    "css:ProfilePage.css": 1100,
    RankingsPage: 3100,
    figures: 300,
  },
  added: {
    api: 1200,
    periods: 600,
    pickState: 400,
  },
};

export default budget;

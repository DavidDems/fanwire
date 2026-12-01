import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-065: the shell reads whether predictions are available
 * (`features/predictions/available.ts`, in the entry, because `AppLayout` is),
 * and gains the Rankings item, the header Notifications link and
 * `TrophyIcon`. Measured with this test's build on the finished
 * implementation: the entry JS grows from 146,776 B to 147,092 B gzip (+316;
 * the declared growth rounded up to the next 100 B) and from 465,400 B to
 * 466,548 B raw (+1,148). `available.ts` uses `api/ok.ts`, so that 140 B lazy
 * chunk now sits in the entry and is gone as a lazy output; and with
 * `useQuery` called in the entry, Rolldown splits TanStack's `queryOptions`
 * (used only by the lazy pages) into a new 58 B shared chunk.
 */
const budget: UnitBudget = {
  unit: "FRONTEND-065",
  entryJsGzipGrowth: 400,
  entryJsRawGrowth: 1200,
  added: { queryOptions: 100 },
  removed: ["ok"],
};

export default budget;

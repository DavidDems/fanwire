import type { UnitBudget } from "../bundle-budget";

/**
 * Brief 52, deliverable 2: the header bell reads the notification list for
 * every signed-in user, so `features/notifications/api.ts` (the list read and
 * its key) moves from the lazy `NotificationsPage` chunk into the entry, with
 * `NotificationsBell`. Measured with this test's build (Windows; each ceiling
 * keeps at least 50 B above the measure, rounded up to the next 100 B).
 *
 * - Entry JS: 471,401 B raw (+1,634 over the base), +320 B over the gzip ceiling.
 * - `NotificationsPage` 2,159 → 1,952 B: the shared read left it.
 */
const budget: UnitBudget = {
  unit: "BRIEF-52-D2",
  entryJsGzipGrowth: 400,
  entryJsRawGrowth: 1700,
  changed: {
    NotificationsPage: 2100,
  },
};

export default budget;

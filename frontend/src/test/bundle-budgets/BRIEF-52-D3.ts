import type { UnitBudget } from "../bundle-budget";

/**
 * Brief 52, deliverable 3: the bell opens a dropdown. The bell keeps only its
 * button and the open state in the entry; `NotificationsDropdown` (with
 * `Popover` and the page's `NotificationRow`) loads on the first press. The
 * clear logic is shared with `NotificationsPage` through
 * `useClearNotifications`, which the build puts in a chunk of its own with the
 * notifications stylesheet (so `NotificationsPage.css` is gone). Measured with
 * this test's build (Windows; each ceiling keeps at least 50 B above the
 * measure, rounded up to the next 100 B).
 *
 * - Entry JS: 472,137 B raw (+736 over D2), +123 B gzip over D2's ceiling.
 * - `NotificationsDropdown` 1,492 B and `useClearNotifications` 1,497 B.
 * - CSS: `NotificationsDropdown` 214 B, `useClearNotifications` 507 B.
 */
const budget: UnitBudget = {
  unit: "BRIEF-52-D3",
  entryJsGzipGrowth: 200,
  entryJsRawGrowth: 800,
  added: {
    NotificationsDropdown: 1600,
    useClearNotifications: 1600,
    "css:NotificationsDropdown.css": 300,
    "css:useClearNotifications.css": 600,
  },
  removed: ["css:NotificationsPage.css"],
};

export default budget;

import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-069: links without underlines (UI review F1). Measured with this
 * test's build on the finished implementation against the same tree without
 * it (Windows; CI's Linux build differs by a few bytes, so each ceiling keeps
 * at least 50 B above the measure, rounded up to the next 100 B).
 *
 * - The entry grows 50 B gzip and 176 B raw: `LinkChevron` and its class,
 *   reached from the entry through the thread's Sign in to reply and
 *   `PickControl`'s Sign in to pick. The entry CSS grows 46 B gzip: the
 *   `:where(a)` rule, `LinkChevron.module.css` and `PostNode`'s `.text a`.
 * - `RecordsTab` 5,960 → 5,963 B, `StatsNavigator` 3,867 → 3,864 B,
 *   `PlayerPage` 3,797 → 3,807 B, `GamePage` 4,328 → 4,324 B (Forecast's
 *   arrow gone, the chevron in), `SchedulePage` 4,004 → 4,016 B,
 *   `css:StatsNav.css` 1,822 → 1,823 B, `css:StatsPicker.css` 469 → 467 B,
 *   `css:NotificationsPage.css` 365 → 403 B and `css:ProfilePage.css`
 *   1,099 → 1,129 B (the prose underlines).
 * - FRONTEND-068 holds `NotificationsPage` (2,184 → 2,206 B), `ProfilePage`
 *   (4,807 → 4,816 B), `PicksThisWeek` (1,181 → 1,199 B) and its CSS
 *   (321 → 343 B); each stays under that unit's ceiling.
 */
const budget: UnitBudget = {
  unit: "FRONTEND-069",
  entryJsGzipGrowth: 100,
  entryJsRawGrowth: 300,
  entryCssGzipGrowth: 100,
  changed: {
    RecordsTab: 6100,
    StatsNavigator: 4000,
    PlayerPage: 3900,
    GamePage: 4400,
    SchedulePage: 4100,
    "css:StatsNav.css": 1900,
    "css:StatsPicker.css": 600,
    "css:NotificationsPage.css": 500,
    "css:ProfilePage.css": 1200,
  },
};

export default budget;

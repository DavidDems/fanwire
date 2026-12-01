/**
 * The Rankings page's periods (`FRONTEND-066`), in US Eastern time, because a
 * pick belongs to its game's Eastern tip-off date (ADR 0038 item 4). A month
 * is keyed `YYYY-MM`, a season `YYYY-YY`; a season starts on 1 August. This
 * is the rule of `features/schedule/days.ts`, carried here rather than
 * imported: features never import each other (`predictions-isolation.test.ts`).
 */
import type { BoardChoice } from "./api";

/** The read's `period`, as the generated schema names it. */
export type PeriodKind = BoardChoice["period"];

/** One option of the Period select. */
export interface PeriodOption {
  /** The address's `?period=` and the read's `key`. */
  key: string;
  period: PeriodKind;
  label: string;
}

const EASTERN = "America/New_York";

const MONTHS = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

/** The month regular seasons tip off in: the list runs back to it. */
const OCTOBER = 10;
/** The month a season starts in. */
const AUGUST = 8;

/** Today's `YYYY-MM-DD` in US Eastern time, whatever the viewer's own zone. */
export function easternToday(now: Date = new Date()): string {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: EASTERN,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(now);
  const part = (type: string) =>
    parts.find((each) => each.type === type)?.value ?? "";
  return `${part("year")}-${part("month")}-${part("day")}`;
}

const DAY_MS = 86_400_000;

/**
 * The coming Sunday of a `YYYY-MM-DD` day, the end of its week (FRONTEND-068's
 * rail card): the day itself on a Sunday. Counted on the calendar date in
 * UTC, so the zone the code runs in cannot move it.
 */
export function comingSunday(day: string): string {
  const at = Date.UTC(
    Number(day.slice(0, 4)),
    Number(day.slice(5, 7)) - 1,
    Number(day.slice(8, 10)),
  );
  const toSunday = (7 - new Date(at).getUTCDay()) % 7;
  return new Date(at + toSunday * DAY_MS).toISOString().slice(0, 10);
}

/** The `YYYY-MM` month key of a `YYYY-MM-DD` day: a month board's `key`. */
export function monthKeyOf(day: string): string {
  return day.slice(0, 7);
}

function monthKey(year: number, month: number): string {
  return `${year}-${String(month).padStart(2, "0")}`;
}

/** "October 2026". */
export function monthLabel(year: number, month: number): string {
  return `${MONTHS[month - 1]} ${year}`;
}

/** "2026–27 season" for the season keyed "2026-27". */
export function seasonLabel(key: string): string {
  return `${key.replace("-", "–")} season`;
}

/** The key of the season a `YYYY-MM-DD` day falls in: "2026-27". */
export function seasonKey(day: string): string {
  const year = Number(day.slice(0, 4));
  const month = Number(day.slice(5, 7));
  const start = month >= AUGUST ? year : year - 1;
  return `${start}-${String((start + 1) % 100).padStart(2, "0")}`;
}

/**
 * The Period select's options for an Eastern day: "This month", each earlier
 * month of the day's season newest first back to October of its first year,
 * then the season. In August and September only "This month" and the season.
 */
export function periodOptions(today: string): PeriodOption[] {
  const year = Number(today.slice(0, 4));
  const month = Number(today.slice(5, 7));
  const season = seasonKey(today);
  const firstYear = Number(season.slice(0, 4));
  const options: PeriodOption[] = [
    { key: monthKey(year, month), period: "month", label: "This month" },
  ];
  let y = year;
  let m = month;
  while (y > firstYear || (y === firstYear && m > OCTOBER)) {
    m -= 1;
    if (m === 0) {
      m = 12;
      y -= 1;
    }
    options.push({
      key: monthKey(y, m),
      period: "month",
      label: monthLabel(y, m),
    });
  }
  options.push({ key: season, period: "season", label: seasonLabel(season) });
  return options;
}

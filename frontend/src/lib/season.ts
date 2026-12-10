/**
 * The NBA calendar's day and season, in US Eastern time, shared by the
 * features that need "today" or "this season" (`features/predictions`, the
 * player page): features never import each other, so the helpers live here.
 * A season is keyed `YYYY-YY` and starts on 1 August.
 */

const EASTERN = "America/New_York";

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

/** The key of the season a `YYYY-MM-DD` day falls in: "2026-27". */
export function seasonKey(day: string): string {
  const year = Number(day.slice(0, 4));
  const month = Number(day.slice(5, 7));
  const start = month >= AUGUST ? year : year - 1;
  return `${start}-${String((start + 1) % 100).padStart(2, "0")}`;
}

/** The Eastern wall clock at `instant`, read as if it were UTC, in ms. */
function easternWallClock(instant: number): number {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: EASTERN,
    hourCycle: "h23",
    year: "numeric",
    month: "numeric",
    day: "numeric",
    hour: "numeric",
    minute: "numeric",
    second: "numeric",
  }).formatToParts(new Date(instant));
  const part = (type: string) =>
    Number(parts.find((each) => each.type === type)?.value ?? 0);
  return Date.UTC(
    part("year"),
    part("month") - 1,
    part("day"),
    part("hour"),
    part("minute"),
    part("second"),
  );
}

/**
 * The real instant of a stored naive US-Eastern timestamp
 * (`2026-12-11T13:00:00`, no zone, as the events routes send a game's
 * `date`), so it can be shown in the viewer's own zone. Two passes over the
 * zone's offset, so a time near a daylight-saving change lands right.
 */
export function easternInstant(naive: string): Date {
  const wall = Date.parse(`${naive}Z`);
  let instant = wall - (easternWallClock(wall) - wall);
  instant = wall - (easternWallClock(instant) - instant);
  return new Date(instant);
}

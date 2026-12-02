/**
 * FRONTEND-066: `features/predictions/periods.ts`, the Rankings page's
 * periods in US Eastern time (`.ai/tasks/FRONTEND-066/task.json`, the periods
 * criterion; `.ai/tasks/FRONTEND-066/brief.md` "Periods").
 *
 * The interface this file pins:
 *
 * - `easternToday(now?: Date): string` — today's `YYYY-MM-DD` in
 *   America/New_York, whatever the process's zone; `now` defaults to the
 *   clock (`new Date()`).
 * - `periodOptions(today: string): PeriodOption[]` — the Period select's
 *   options for an Eastern day, `{ key, period, label }` each: "This month"
 *   (the day's month, key `YYYY-MM`, period "month"), then each earlier month
 *   of the day's season newest first ("October 2026"), back to October of
 *   the season's first year, then the season ("2026–27 season", key
 *   `YYYY-YY`, period "season"). A season starts on 1 August (the rule of
 *   `features/schedule/days.ts`, carried here, not imported).
 *
 * Fixed clocks, as `SchedulePage.test.tsx` sets them.
 */
import { afterEach, describe, expect, it, vi } from "vitest";

import { easternToday, periodOptions } from "./periods";

function clock(iso: string): void {
  vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ["Date"] });
  vi.setSystemTime(new Date(iso));
}

afterEach(() => {
  vi.useRealTimers();
});

describe("easternToday", () => {
  it("is still 30 November at 23:30 Eastern, when UTC is already in December", () => {
    clock("2026-11-30T23:30:00-05:00");

    expect(easternToday()).toBe("2026-11-30");
  });

  it("is 1 December at 00:30 Eastern", () => {
    clock("2026-12-01T00:30:00-05:00");

    expect(easternToday()).toBe("2026-12-01");
  });

  it("reads the instant it is given, in daylight time too (UTC-4)", () => {
    expect(easternToday(new Date("2026-11-01T03:30:00Z"))).toBe("2026-10-31");
    expect(easternToday(new Date("2026-10-15T04:30:00Z"))).toBe("2026-10-15");
  });
});

describe("periodOptions", () => {
  it("lists This month, then October, then the season, in November", () => {
    expect(periodOptions("2026-11-30")).toEqual([
      { key: "2026-11", period: "month", label: "This month" },
      { key: "2026-10", period: "month", label: "October 2026" },
      { key: "2026-27", period: "season", label: "2026–27 season" },
    ]);
  });

  it("makes December this month from 1 December", () => {
    expect(periodOptions("2026-12-01")).toEqual([
      { key: "2026-12", period: "month", label: "This month" },
      { key: "2026-11", period: "month", label: "November 2026" },
      { key: "2026-10", period: "month", label: "October 2026" },
      { key: "2026-27", period: "season", label: "2026–27 season" },
    ]);
  });

  it("lists March back to October 2026 on 10 March 2027, across the year", () => {
    expect(periodOptions("2027-03-10")).toEqual([
      { key: "2027-03", period: "month", label: "This month" },
      { key: "2027-02", period: "month", label: "February 2027" },
      { key: "2027-01", period: "month", label: "January 2027" },
      { key: "2026-12", period: "month", label: "December 2026" },
      { key: "2026-11", period: "month", label: "November 2026" },
      { key: "2026-10", period: "month", label: "October 2026" },
      { key: "2026-27", period: "season", label: "2026–27 season" },
    ]);
  });

  it("holds only This month and the season in October, the season's first month", () => {
    expect(periodOptions("2026-10-21")).toEqual([
      { key: "2026-10", period: "month", label: "This month" },
      { key: "2026-27", period: "season", label: "2026–27 season" },
    ]);
  });

  it("holds only This month and the new season in September (before October)", () => {
    expect(periodOptions("2026-09-15")).toEqual([
      { key: "2026-09", period: "month", label: "This month" },
      { key: "2026-27", period: "season", label: "2026–27 season" },
    ]);
  });

  it("starts the new season on 1 August", () => {
    expect(periodOptions("2026-08-01")).toEqual([
      { key: "2026-08", period: "month", label: "This month" },
      { key: "2026-27", period: "season", label: "2026–27 season" },
    ]);
  });

  it("keeps 31 July in the old season, back to its October", () => {
    expect(periodOptions("2026-07-31")).toEqual([
      { key: "2026-07", period: "month", label: "This month" },
      { key: "2026-06", period: "month", label: "June 2026" },
      { key: "2026-05", period: "month", label: "May 2026" },
      { key: "2026-04", period: "month", label: "April 2026" },
      { key: "2026-03", period: "month", label: "March 2026" },
      { key: "2026-02", period: "month", label: "February 2026" },
      { key: "2026-01", period: "month", label: "January 2026" },
      { key: "2025-12", period: "month", label: "December 2025" },
      { key: "2025-11", period: "month", label: "November 2025" },
      { key: "2025-10", period: "month", label: "October 2025" },
      { key: "2025-26", period: "season", label: "2025–26 season" },
    ]);
  });
});

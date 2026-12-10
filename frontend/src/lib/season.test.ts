/**
 * FRONTEND-073: `lib/season.ts`, the season helpers the player page and the
 * predictions feature share. They moved here from
 * `features/predictions/periods.ts`, because a feature never imports another
 * (`features/players` may not import `features/predictions`); `periods.ts`
 * now imports them from here and defines neither.
 *
 * The interface this file pins:
 *
 * - `easternToday(now?: Date): string` — today's `YYYY-MM-DD` in
 *   America/New_York, whatever the process's zone; `now` defaults to the
 *   clock (`new Date()`). (Its cases moved from `periods.test.ts`.)
 * - `seasonKey(day: string): string` — the `YYYY-YY` key of the season a
 *   `YYYY-MM-DD` day falls in; a season starts on 1 August.
 * - `lib/season.ts` imports nothing under `features/`.
 */
import { afterEach, describe, expect, it, vi } from "vitest";

import { readSrcFile } from "../test/css";
import { easternToday, seasonKey } from "./season";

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

describe("seasonKey", () => {
  it.each([
    ["2026-12-09", "2026-27"],
    ["2027-03-10", "2026-27"],
    ["2026-08-01", "2026-27"],
    ["2026-07-31", "2025-26"],
    ["2026-01-01", "2025-26"],
    ["2099-10-21", "2099-00"],
  ])("puts %s in the %s season", (day, season) => {
    expect(seasonKey(day)).toBe(season);
  });

  it("gives the player page's current season from the Eastern day", () => {
    clock("2026-12-09T17:00:00Z");

    expect(seasonKey(easternToday())).toBe("2026-27");
  });
});

describe("where the helpers live", () => {
  it("lib/season.ts imports nothing under features/", () => {
    const source = readSrcFile("lib/season.ts");

    expect(source).not.toMatch(/from\s+["'][^"']*features\//);
  });

  it("periods.ts no longer defines them: it imports them from lib/season", () => {
    const source = readSrcFile("features/predictions/periods.ts");

    expect(source).not.toMatch(/function\s+easternToday\b/);
    expect(source).not.toMatch(/function\s+seasonKey\b/);
    expect(source).toMatch(/from\s+["']\.\.\/\.\.\/lib\/season["']/);
  });
});

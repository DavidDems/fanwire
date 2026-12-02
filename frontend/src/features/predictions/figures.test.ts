/**
 * FRONTEND-062: the forecast's figures, `features/predictions/figures.ts`.
 *
 * The interface this file pins:
 *
 * - `splitPercent(homeWinProb: number)` → `{ home, away }`, whole percents.
 *   `home_win_prob` is a JSON number rounded to 4 places, so it is an exact
 *   number of basis points: the home share is rounded half up from basis
 *   points (`Math.floor((bp + 50) / 100)`), clamped to 1..99, and
 *   `away = 100 - home`. The two sides are never rounded separately (0.645
 *   would read 65 and 36), so they always sum to 100.
 * - `percentText(n)` → `"64 %"`: a no-break space before the sign, so a
 *   figure never wraps away from it.
 * - `favourite(split)` → `"home" | "away"`: the side with the larger share;
 *   the home side at 50/50.
 * - `predictionSentence(split, home, away)`, `home` and `away` the two
 *   `TeamRefOut`s: the accessible sentence, favourite first, full team names,
 *   the word "percent": "Our prediction: Phoenix Suns 64 percent, Toronto
 *   Raptors 36 percent".
 */
import { describe, expect, it } from "vitest";

import { TEST_AWAY_TEAM, TEST_HOME_TEAM } from "../../test/games";
import {
  favourite,
  percentText,
  predictionSentence,
  splitPercent,
} from "./figures";

describe("splitPercent", () => {
  it.each([
    [0.6449, 64, 36],
    [0.645, 65, 35],
    [0.5, 50, 50],
    [0.3551, 36, 64],
    [0.355, 36, 64],
    [0.3549, 35, 65],
    [0.5512, 55, 45],
    [0.2049, 20, 80],
    [0.0004, 1, 99],
    [0.9996, 99, 1],
    [0, 1, 99],
    [1, 99, 1],
    [0.0149, 1, 99],
    [0.015, 2, 98],
    [0.985, 99, 1],
    [0.9849, 98, 2],
  ])("%s gives home %i, away %i", (probability, home, away) => {
    expect(splitPercent(probability)).toEqual({ home, away });
  });

  it("never rounds the two sides separately: 0.645 sums to 100, not 101", () => {
    const { home, away } = splitPercent(0.645);

    expect(home + away).toBe(100);
  });

  it("rounds every basis point from 0 to 10000 half up, clamped to 1..99, the two summing to 100", () => {
    const wrong: string[] = [];
    for (let bp = 0; bp <= 10_000; bp += 1) {
      const probability = bp / 10_000;
      const expected = Math.min(99, Math.max(1, Math.floor((bp + 50) / 100)));
      const { home, away } = splitPercent(probability);
      if (
        home !== expected ||
        away !== 100 - expected ||
        !Number.isInteger(home) ||
        !Number.isInteger(away)
      )
        wrong.push(`${probability}: ${home}/${away}, want ${expected}`);
    }

    expect(wrong).toEqual([]);
  });
});

describe("percentText", () => {
  it.each([
    [64, "64 %"],
    [36, "36 %"],
    [1, "1 %"],
    [99, "99 %"],
    [50, "50 %"],
  ])("%i reads %j: a no-break space before the sign", (value, text) => {
    expect(percentText(value)).toBe(text);
  });

  it("has no ordinary space a line could break at", () => {
    expect(percentText(64)).not.toContain(" ");
  });
});

describe("favourite", () => {
  it.each([
    [{ home: 64, away: 36 }, "home"],
    [{ home: 36, away: 64 }, "away"],
    [{ home: 50, away: 50 }, "home"],
    [{ home: 49, away: 51 }, "away"],
    [{ home: 51, away: 49 }, "home"],
  ] as const)("%j: the %s side", (split, side) => {
    expect(favourite(split)).toBe(side);
  });
});

describe("predictionSentence", () => {
  // `testGameDetail()`'s teams: Phoenix Suns (away) at Toronto Raptors (home).
  const home = TEST_HOME_TEAM;
  const away = TEST_AWAY_TEAM;

  it("names the favourite first, by full name, with the word percent", () => {
    expect(predictionSentence(splitPercent(0.3551), home, away)).toBe(
      "Our prediction: Phoenix Suns 64 percent, Toronto Raptors 36 percent",
    );
  });

  it("puts the home team first when it is the favourite", () => {
    expect(predictionSentence(splitPercent(0.6449), home, away)).toBe(
      "Our prediction: Toronto Raptors 64 percent, Phoenix Suns 36 percent",
    );
  });

  it("puts the home team first at 50/50", () => {
    expect(predictionSentence(splitPercent(0.5), home, away)).toBe(
      "Our prediction: Toronto Raptors 50 percent, Phoenix Suns 50 percent",
    );
  });

  it("never uses the abbreviations or a percent sign", () => {
    const sentence = predictionSentence(splitPercent(0.3551), home, away);

    expect(sentence).not.toMatch(/\bPHX\b|\bTOR\b|%/);
  });
});

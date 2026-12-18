/**
 * The `picks_settled` notification's words (brief 52 decision 8), from the
 * `NotificationOut.picks` counts: exactly "Your picks: C-W", correct then
 * wrong ("Your picks: 6-4"). One pure function builds them:
 *
 *   picksSettledText({ won, lost, voided, points }): string
 *
 * - Voids and points are not shown beside won and lost (the human's decision).
 * - A day with nothing but voids has no correct-wrong to show, so it keeps its
 *   own words: one void, "Your pick was not counted: the game was postponed."
 *   (the row has only `void_nba_game_id`, which names no teams); several,
 *   "Your picks: 2 not counted: the games were postponed."
 */
import { describe, expect, it } from "vitest";

import type { components } from "../../api/schema";
import { picksSettledText } from "./picksSettled";

type PicksSummaryOut = components["schemas"]["PicksSummaryOut"];

describe("picksSettledText", () => {
  it("words correct then wrong", () => {
    expect(picksSettledText({ won: 6, lost: 4, voided: 0, points: 68 })).toBe(
      "Your picks: 6-4",
    );
  });

  it("shows a zero count rather than leaving it out", () => {
    expect(picksSettledText({ won: 2, lost: 0, voided: 0, points: 30 })).toBe(
      "Your picks: 2-0",
    );
    expect(picksSettledText({ won: 0, lost: 3, voided: 0, points: 0 })).toBe(
      "Your picks: 0-3",
    );
  });

  it("leaves out voids and points", () => {
    expect(picksSettledText({ won: 6, lost: 4, voided: 2, points: 68 })).toBe(
      "Your picks: 6-4",
    );
    expect(picksSettledText({ won: 1, lost: 2, voided: 0, points: -14 })).toBe(
      "Your picks: 1-2",
    );
    expect(picksSettledText({ won: 0, lost: 1, voided: 1, points: 0 })).toBe(
      "Your picks: 0-1",
    );
  });

  it("words one void alone without naming the game", () => {
    expect(picksSettledText({ won: 0, lost: 0, voided: 1, points: 0 })).toBe(
      "Your pick was not counted: the game was postponed.",
    );
  });

  it("words several voids alone", () => {
    expect(picksSettledText({ won: 0, lost: 0, voided: 2, points: 0 })).toBe(
      "Your picks: 2 not counted: the games were postponed.",
    );
    expect(picksSettledText({ won: 0, lost: 0, voided: 3, points: 0 })).toBe(
      "Your picks: 3 not counted: the games were postponed.",
    );
  });

  it("takes a whole PicksSummaryOut as NotificationOut carries it", () => {
    const summary: PicksSummaryOut = {
      won: 6,
      lost: 4,
      voided: 1,
      points: 68,
      void_nba_game_id: 22600012,
    };

    expect(picksSettledText(summary)).toBe("Your picks: 6-4");
  });
});

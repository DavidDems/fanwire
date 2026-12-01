/**
 * FRONTEND-068: the `picks_settled` notification's words, from the count
 * fields NOTIFICATIONS-003 adds to `NotificationOut` (`picks`, a
 * `PicksSummaryOut`). One pure function builds them, pinned case by case:
 *
 *   picksSettledText({ won, lost, voided, points }): string
 *
 * exported from `features/notifications/picksSettled.ts`. It takes the four
 * counts (a whole `PicksSummaryOut` fits the same parameter) and returns the
 * sentence; the row makes it one link.
 *
 * - Won and lost (ADR 0040 item 6): "Your picks: 6 won, 4 lost · +68
 *   points", both counts always shown, " · 1 not counted" appended when
 *   `voided` is 1 or more.
 * - Points are signed: "+" for 0 or more, U+2212 (not a hyphen) for a
 *   negative run (a reversal), and "point" at exactly 1 or −1.
 * - One void alone (`won` + `lost` = 0, `voided` = 1, ADR 0040 item 7). The
 *   spec's "Your pick for BOS–MIA was not counted: the game was postponed."
 *   needs the void game's teams, and NOTIFICATIONS-003 exposes only
 *   `void_nba_game_id`, while the predictions game read carries no team
 *   names: no read the API can answer cheaply names them. The Director's
 *   decision: the row reads "Your pick was not counted: the game was
 *   postponed." and makes no read for it.
 * - Several voids alone, the one case ADR 0040 does not word (the Director's
 *   default, open to the human): "Your picks: 2 not counted: the games were
 *   postponed."
 */
import { describe, expect, it } from "vitest";

import type { components } from "../../api/schema";
import { picksSettledText } from "./picksSettled";

type PicksSummaryOut = components["schemas"]["PicksSummaryOut"];

const MINUS = "−";

describe("picksSettledText", () => {
  it("words won and lost with no void", () => {
    expect(picksSettledText({ won: 6, lost: 4, voided: 0, points: 68 })).toBe(
      "Your picks: 6 won, 4 lost · +68 points",
    );
  });

  it("appends one not counted", () => {
    expect(picksSettledText({ won: 6, lost: 4, voided: 1, points: 68 })).toBe(
      "Your picks: 6 won, 4 lost · +68 points · 1 not counted",
    );
  });

  it("appends two not counted", () => {
    expect(picksSettledText({ won: 6, lost: 4, voided: 2, points: 68 })).toBe(
      "Your picks: 6 won, 4 lost · +68 points · 2 not counted",
    );
  });

  it("shows a zero count rather than leaving it out", () => {
    expect(picksSettledText({ won: 2, lost: 0, voided: 0, points: 30 })).toBe(
      "Your picks: 2 won, 0 lost · +30 points",
    );
    expect(picksSettledText({ won: 0, lost: 3, voided: 0, points: 0 })).toBe(
      "Your picks: 0 won, 3 lost · +0 points",
    );
  });

  it("keeps the counts when a lost pick settles beside a void", () => {
    expect(picksSettledText({ won: 0, lost: 1, voided: 1, points: 0 })).toBe(
      "Your picks: 0 won, 1 lost · +0 points · 1 not counted",
    );
  });

  it("words one void alone without naming the game (the Director's default)", () => {
    expect(picksSettledText({ won: 0, lost: 0, voided: 1, points: 0 })).toBe(
      "Your pick was not counted: the game was postponed.",
    );
  });

  it("words several voids alone (the Director's default)", () => {
    expect(picksSettledText({ won: 0, lost: 0, voided: 2, points: 0 })).toBe(
      "Your picks: 2 not counted: the games were postponed.",
    );
    expect(picksSettledText({ won: 0, lost: 0, voided: 3, points: 0 })).toBe(
      "Your picks: 3 not counted: the games were postponed.",
    );
  });

  it("signs negative points with U+2212, never a hyphen", () => {
    const text = picksSettledText({ won: 1, lost: 2, voided: 0, points: -14 });

    expect(text).toBe(`Your picks: 1 won, 2 lost · ${MINUS}14 points`);
    expect(text).not.toContain("-");
  });

  it("says point, not points, at exactly +1", () => {
    expect(picksSettledText({ won: 1, lost: 0, voided: 0, points: 1 })).toBe(
      "Your picks: 1 won, 0 lost · +1 point",
    );
  });

  it("says point, not points, at exactly −1", () => {
    expect(picksSettledText({ won: 0, lost: 1, voided: 0, points: -1 })).toBe(
      `Your picks: 0 won, 1 lost · ${MINUS}1 point`,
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

    expect(picksSettledText(summary)).toBe(
      "Your picks: 6 won, 4 lost · +68 points · 1 not counted",
    );
  });
});

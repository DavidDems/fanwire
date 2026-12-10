/**
 * FRONTEND-075 (UI review F20): the community line's words,
 * `communityText(community, home, away)` in `features/predictions/figures.ts`.
 *
 * The interface this file pins:
 *
 * - `communityText(community: CommunitySplitOut | null, home: TeamRefOut,
 *   away: TeamRefOut): string | null`, pure. `CommunityLine` renders its
 *   result, and renders nothing when it is `null`.
 * - `null` when `community` is `null` or `community.picks` is 0: no line.
 * - 10 picks or more, unequal whole percents (`communitySplit`): "<share> of
 *   <picks> fans picked <abbreviation of the larger side>", the share in the
 *   house form (`percentText`, a no-break space before the sign):
 *   "64 % of 52 fans picked TOR". A 50–50 split: "<picks> fans split 50–50".
 * - 1 to 9 picks: the count alone, the larger side's count
 *   `Math.round(picks × that side's share)` (the API rounds its shares, so
 *   never by floor: 7 × 0.5714 is 3.9998, which is 4): "4 fans picked PHX",
 *   "1 fan picked TOR" for one. An even split: "<picks> fans split
 *   <half>–<half>", "2 fans split 1–1".
 * - Every dash between figures is an en dash (U+2013).
 */
import { describe, expect, it } from "vitest";

import type { components } from "../../api/schema";
import { TEST_AWAY_TEAM, TEST_HOME_TEAM } from "../../test/games";
import { communityText } from "./figures";

type CommunitySplitOut = components["schemas"]["CommunitySplitOut"];

/** TOR at home, PHX away. */
const HOME = TEST_HOME_TEAM;
const AWAY = TEST_AWAY_TEAM;

const NBSP = " ";
const EN_DASH = "–";

function community(
  homeShare: number,
  awayShare: number,
  picks: number,
): CommunitySplitOut {
  return { home_share: homeShare, away_share: awayShare, picks };
}

function text(split: CommunitySplitOut | null): string | null {
  return communityText(split, HOME, AWAY);
}

describe("communityText, 10 picks or more", () => {
  it("names the share, the count and the larger side: 64 % of 52 fans picked TOR", () => {
    expect(text(community(0.6449, 0.3551, 52))).toBe(
      `64${NBSP}% of 52 fans picked TOR`,
    );
  });

  it("names the away side when its share is larger: 65 % of 52 fans picked PHX", () => {
    expect(text(community(0.3549, 0.6451, 52))).toBe(
      `65${NBSP}% of 52 fans picked PHX`,
    );
  });

  it("reads a 50–50 split with the count: 52 fans split 50–50", () => {
    expect(text(community(0.5, 0.5, 52))).toBe(`52 fans split 50${EN_DASH}50`);
  });

  it("at exactly 10 picks, still the share: 70 % of 10 fans picked TOR", () => {
    expect(text(community(0.7, 0.3, 10))).toBe(
      `70${NBSP}% of 10 fans picked TOR`,
    );
  });

  it("at exactly 10 picks, an even split: 10 fans split 50–50", () => {
    expect(text(community(0.5, 0.5, 10))).toBe(`10 fans split 50${EN_DASH}50`);
  });
});

describe("communityText, 1 to 9 picks", () => {
  it("at 9 picks, the larger side's count alone: 6 fans picked TOR", () => {
    expect(text(community(0.6667, 0.3333, 9))).toBe("6 fans picked TOR");
  });

  it("at 9 picks, the away side's count when it is larger: 5 fans picked PHX", () => {
    expect(text(community(0.4444, 0.5556, 9))).toBe("5 fans picked PHX");
  });

  it("rounds the count, never floors it: 7 × 0.5714 reads 4 fans picked PHX", () => {
    expect(text(community(0.4286, 0.5714, 7))).toBe("4 fans picked PHX");
  });

  it("3 picks split 2–1: 2 fans picked TOR", () => {
    expect(text(community(0.6667, 0.3333, 3))).toBe("2 fans picked TOR");
  });

  it("one pick, singular: 1 fan picked TOR", () => {
    expect(text(community(1, 0, 1))).toBe("1 fan picked TOR");
  });

  it("one pick on the away side, singular: 1 fan picked PHX", () => {
    expect(text(community(0, 1, 1))).toBe("1 fan picked PHX");
  });

  it("an even split of 2: 2 fans split 1–1", () => {
    expect(text(community(0.5, 0.5, 2))).toBe(`2 fans split 1${EN_DASH}1`);
  });

  it("an even split of 4: 4 fans split 2–2", () => {
    expect(text(community(0.5, 0.5, 4))).toBe(`4 fans split 2${EN_DASH}2`);
  });

  it("never reads a percentage under 10 picks", () => {
    for (const split of [
      community(0.6667, 0.3333, 9),
      community(0.5, 0.5, 2),
      community(1, 0, 1),
    ])
      expect(text(split)).not.toMatch(/%/);
  });
});

describe("communityText, no line", () => {
  it("is null when community is null", () => {
    expect(text(null)).toBeNull();
  });

  it("is null when no one picked", () => {
    expect(text(community(0, 0, 0))).toBeNull();
  });
});

describe("communityText's dashes", () => {
  it("are en dashes, never hyphen-minus", () => {
    for (const split of [community(0.5, 0.5, 52), community(0.5, 0.5, 2)]) {
      const line = text(split);
      expect(line).toContain(EN_DASH);
      expect(line).not.toMatch(/-/);
    }
  });
});

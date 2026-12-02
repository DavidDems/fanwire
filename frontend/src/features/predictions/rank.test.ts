/**
 * FRONTEND-066: `features/predictions/rank.ts`, the Rankings page's rank text
 * (`.ai/tasks/FRONTEND-066/task.json`, the shared-rank criterion; ADR 0038
 * item 4: ranks are shared, 1, 2, 2, 4).
 *
 * - `ordinal(n)`: the English ordinal, "1st", "2nd", "3rd", "4th"; 11th to
 *   13th (and 111th to 113th) take "th" whatever their last digit.
 * - `rankText(rank, tied)`: the visible rank, "T-2" when shared, else "2".
 *   The hidden "Tied for 2nd" beside it is the page's (`RankingsPage.test.tsx`).
 */
import { describe, expect, it } from "vitest";

import { ordinal, rankText } from "./rank";

describe("ordinal", () => {
  it.each([
    [1, "1st"],
    [2, "2nd"],
    [3, "3rd"],
    [4, "4th"],
    [11, "11th"],
    [12, "12th"],
    [13, "13th"],
    [21, "21st"],
    [22, "22nd"],
    [23, "23rd"],
    [101, "101st"],
    [111, "111th"],
    [112, "112th"],
  ])("writes %i as %s", (n, text) => {
    expect(ordinal(n)).toBe(text);
  });
});

describe("rankText", () => {
  it.each([
    [2, true, "T-2"],
    [2, false, "2"],
    [1, true, "T-1"],
    [11, true, "T-11"],
    [104, false, "104"],
  ])("writes rank %i (tied %s) as %s", (rank, tied, text) => {
    expect(rankText(rank, tied)).toBe(text);
  });
});

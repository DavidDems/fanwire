/**
 * FRONTEND-067: a pick's state in words, one owner for them
 * (`frontend/src/lib/pickState.ts`). FRONTEND-064's pick control, this unit's
 * "Your picks" list and FRONTEND-068's rail card and post card all say a
 * pick's state with these words, and only this helper spells them:
 *
 * - "Locks 7:30 PM ET" before the lock: `lock_at` in US Eastern time whatever
 *   the process's zone, ICU's U+202F before "PM" made a plain space, and a
 *   time-TBD game's 00:00 lock "Locks 12:00 AM ET";
 * - "Locked" from the lock until the pick is settled;
 * - "Won +14", "Lost", "Postponed, not counted" once settled.
 *
 * The interface:
 *
 * - `lockText(lockAt: string): string` is the "Locks <time> ET" line.
 * - `pickStateText(pick: PickStateInput, now?: Date): string`, where
 *   `PickStateInput` is `{ status, lockAt, points, gameState? }`: `status` the
 *   pick's (`open`, `won`, `lost`, `void`), `lockAt` its `lock_at`, `points`
 *   its `points_if_correct`, and `gameState` the game's state when the caller
 *   has one (`PredictionGameOut.state`: `open`, `locked`, `settled`, `void`).
 *   A settled status decides alone. An open pick takes the game's state when
 *   given (the server's lock, ADR 0039 item 2: `open` is "Locks…" whatever the
 *   clock, `locked` and `settled` are "Locked", `void` "Postponed, not
 *   counted"); without one (`/me/picks` has no game state), the clock decides:
 *   before `lockAt` "Locks…", from it on "Locked". `now` defaults to the
 *   current time.
 *
 * And statically: `features/predictions/PickControl.tsx` imports the helper
 * from `lib/pickState` and spells none of the words itself.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { afterEach, describe, expect, it, vi } from "vitest";

import { SRC_DIR } from "../test/css";
import {
  BOS_AT_MIA_LOCK,
  OCT_24_LOCK,
  PHX_AT_NYK_TBD_LOCK,
  clockAt,
  processZone,
} from "../test/my-picks";
import { lockText, pickStateText, type PickStateInput } from "./pickState";

/** Noon EST on 28 November: before `BOS_AT_MIA_LOCK`. */
const BEFORE = new Date("2026-11-28T17:00:00Z");
/** 8:00 PM EST on 28 November: after it. */
const AFTER = new Date("2026-11-29T01:00:00Z");

function pick(overrides: Partial<PickStateInput> = {}): PickStateInput {
  return {
    status: "open",
    lockAt: BOS_AT_MIA_LOCK,
    points: 14,
    ...overrides,
  };
}

let restoreZone: (() => void) | null = null;

afterEach(() => {
  restoreZone?.();
  restoreZone = null;
  vi.useRealTimers();
});

describe("lockText: the lock in US Eastern time", () => {
  it.each([
    [
      "an EST lock (00:30 UTC on 29 November)",
      BOS_AT_MIA_LOCK,
      "Locks 7:30 PM ET",
    ],
    ["an EDT lock (23:30 UTC on 24 October)", OCT_24_LOCK, "Locks 7:30 PM ET"],
    [
      "a time-TBD game's 00:00 Eastern lock",
      PHX_AT_NYK_TBD_LOCK,
      "Locks 12:00 AM ET",
    ],
  ])("%s reads %s", (_name, lockAt, want) => {
    expect(lockText(lockAt)).toBe(want);
  });

  it.each(["Asia/Tokyo", "America/Los_Angeles", "UTC"])(
    "reads the same with the process in %s",
    (zone) => {
      restoreZone = processZone(zone);

      expect(lockText(BOS_AT_MIA_LOCK)).toBe("Locks 7:30 PM ET");
      expect(lockText(PHX_AT_NYK_TBD_LOCK)).toBe("Locks 12:00 AM ET");
    },
  );

  it("has no narrow no-break space (U+202F) in it", () => {
    expect(lockText(BOS_AT_MIA_LOCK)).not.toMatch(/ /);
    expect(lockText(PHX_AT_NYK_TBD_LOCK)).not.toMatch(/ /);
  });
});

describe("pickStateText: a settled pick", () => {
  it.each([
    ["won, 14 points", pick({ status: "won", points: 14 }), "Won +14"],
    ["won, 9 points", pick({ status: "won", points: 9 }), "Won +9"],
    ["lost", pick({ status: "lost" }), "Lost"],
    ["void", pick({ status: "void" }), "Postponed, not counted"],
  ])("%s reads its word whatever the clock", (_name, input, want) => {
    expect(pickStateText(input, BEFORE)).toBe(want);
    expect(pickStateText(input, AFTER)).toBe(want);
  });

  it("is decided by its status even when the game's state is given", () => {
    expect(
      pickStateText(pick({ status: "won", gameState: "settled" }), AFTER),
    ).toBe("Won +14");
    expect(
      pickStateText(pick({ status: "lost", gameState: "settled" }), AFTER),
    ).toBe("Lost");
  });
});

describe("pickStateText: an open pick, no game state (the clock decides)", () => {
  it("before the lock reads Locks <time> ET", () => {
    expect(pickStateText(pick(), BEFORE)).toBe("Locks 7:30 PM ET");
  });

  it("a time-TBD game before its lock reads Locks 12:00 AM ET", () => {
    expect(pickStateText(pick({ lockAt: PHX_AT_NYK_TBD_LOCK }), BEFORE)).toBe(
      "Locks 12:00 AM ET",
    );
  });

  it("at the lock itself reads Locked", () => {
    expect(pickStateText(pick(), new Date(BOS_AT_MIA_LOCK))).toBe("Locked");
  });

  it("a millisecond before the lock still reads Locks", () => {
    const justBefore = new Date(new Date(BOS_AT_MIA_LOCK).getTime() - 1);

    expect(pickStateText(pick(), justBefore)).toBe("Locks 7:30 PM ET");
  });

  it("after the lock reads Locked", () => {
    expect(pickStateText(pick(), AFTER)).toBe("Locked");
  });

  it("with gameState null, the clock decides as well", () => {
    expect(pickStateText(pick({ gameState: null }), BEFORE)).toBe(
      "Locks 7:30 PM ET",
    );
    expect(pickStateText(pick({ gameState: null }), AFTER)).toBe("Locked");
  });

  it("reads the current time when no `now` is passed", () => {
    clockAt("2026-11-28T17:00:00Z");
    expect(pickStateText(pick())).toBe("Locks 7:30 PM ET");

    vi.setSystemTime(AFTER);
    expect(pickStateText(pick())).toBe("Locked");
  });
});

describe("pickStateText: an open pick with the game's state (the server decides)", () => {
  it("an open game reads Locks <time> ET, even past lock_at on the clock", () => {
    expect(pickStateText(pick({ gameState: "open" }), BEFORE)).toBe(
      "Locks 7:30 PM ET",
    );
    expect(pickStateText(pick({ gameState: "open" }), AFTER)).toBe(
      "Locks 7:30 PM ET",
    );
  });

  it("a locked game reads Locked, even before lock_at on the clock", () => {
    expect(pickStateText(pick({ gameState: "locked" }), BEFORE)).toBe("Locked");
  });

  it("a settled game whose pick is not settled yet reads Locked (ADR 0049 item 4)", () => {
    expect(pickStateText(pick({ gameState: "settled" }), AFTER)).toBe("Locked");
  });

  it("a void game reads Postponed, not counted", () => {
    expect(pickStateText(pick({ gameState: "void" }), AFTER)).toBe(
      "Postponed, not counted",
    );
  });
});

// --- One owner for the words ----------------------------------------------------

const PICK_CONTROL = join(
  SRC_DIR,
  "features",
  "predictions",
  "PickControl.tsx",
);
const HELPER = join(SRC_DIR, "lib", "pickState");

function withoutComments(source: string): string {
  return source
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .replace(/(^|\s)\/\/[^\n]*/g, "$1");
}

function importSpecifiers(source: string): string[] {
  const stripped = withoutComments(source);
  return [...stripped.matchAll(/\bfrom\s*["']([^"']+)["']/g)].map(
    (match) => match[1],
  );
}

/** Does `specifier`, imported from `file`, resolve to `src/lib/pickState`? */
function isHelper(file: string, specifier: string): boolean {
  if (!specifier.startsWith(".")) return false;
  return (
    join(file, "..", ...specifier.split("/")).replace(/\.[cm]?[jt]sx?$/, "") ===
    HELPER
  );
}

/** The state words, spelled anywhere outside a comment. */
const STATE_WORDS: [string, RegExp][] = [
  ["Postponed, not counted", /Postponed, not counted/],
  ["Won +", /Won \+/],
  ["Lost", /\bLost\b/],
  ["Locked", /\bLocked\b/],
  ["Locks", /\bLocks\b/],
];

function spelled(source: string): string[] {
  const stripped = withoutComments(source);
  return STATE_WORDS.filter(([, pattern]) => pattern.test(stripped)).map(
    ([word]) => word,
  );
}

describe("the pick control says a pick's state through lib/pickState", () => {
  it("PickControl.tsx imports lib/pickState", () => {
    const specifiers = importSpecifiers(readFileSync(PICK_CONTROL, "utf8"));

    expect(specifiers.length, "no imports parsed").toBeGreaterThan(0);
    expect(
      specifiers.filter((specifier) => isHelper(PICK_CONTROL, specifier)),
      "PickControl.tsx does not import ../../lib/pickState",
    ).not.toEqual([]);
  });

  it("PickControl.tsx spells none of the state words itself", () => {
    expect(spelled(readFileSync(PICK_CONTROL, "utf8"))).toEqual([]);
  });

  it("finds a spelled word when there is one, and none in a comment (guards the sweep)", () => {
    expect(spelled('<Badge variant="neutral">Locked</Badge>')).toEqual([
      "Locked",
    ]);
    expect(spelled("<span>Locks {lockTime(at)} ET</span>")).toEqual(["Locks"]);
    expect(spelled("<Badge>Won +{points}</Badge>")).toEqual(["Won +"]);
    expect(spelled('badge = "Lost";')).toEqual(["Lost"]);
    expect(spelled("<Badge>Postponed, not counted</Badge>")).toEqual([
      "Postponed, not counted",
    ]);
    expect(spelled('// "Locked" until settled\nconst x = isLocked;')).toEqual(
      [],
    );
    expect(spelled('detail === "pick_locked"')).toEqual([]);
    expect(isHelper(PICK_CONTROL, "../../lib/pickState")).toBe(true);
    expect(isHelper(PICK_CONTROL, "../../lib/pickState.ts")).toBe(true);
    expect(isHelper(PICK_CONTROL, "../../lib/format")).toBe(false);
  });
});

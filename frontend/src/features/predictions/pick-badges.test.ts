/**
 * FRONTEND-064, pinned statically: the pick control uses `Badge`'s existing
 * variants and adds none (`components-shared.md` Badge).
 *
 * - `components/ui/Badge.tsx` still offers exactly `neutral`, `live` and
 *   `outline`: the unit leaves `components/ui` unchanged.
 * - Every `<Badge variant="…">` in the shipped `features/predictions/` sources
 *   is `neutral` or `outline`, and there is at least one (the pick states'
 *   "Locked", "Won +N", "Lost", "Postponed, not counted"); a variant passed
 *   as anything but a string literal is flagged, since it cannot be checked.
 *
 * Comments are stripped first: stripping can only hide a match, never invent
 * one.
 */
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import { SRC_DIR } from "../../test/css";

const PREDICTIONS_DIR = join(SRC_DIR, "features", "predictions");
const BADGE = join(SRC_DIR, "components", "ui", "Badge.tsx");

function withoutComments(source: string): string {
  return source
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .replace(/(^|\s)\/\/[^\n]*/g, "$1");
}

function shipped(directory: string): string[] {
  const found: string[] = [];
  for (const entry of readdirSync(directory)) {
    const full = join(directory, entry);
    if (statSync(full).isDirectory()) found.push(...shipped(full));
    else if (/\.tsx?$/.test(entry) && !/\.test\.tsx?$/.test(entry))
      found.push(full);
  }
  return found;
}

/** The `variant` of every `<Badge …>` in `source`: the literal, or `?` when not a string literal. */
function badgeVariants(source: string): string[] {
  const found: string[] = [];
  for (const match of withoutComments(source).matchAll(/<Badge\b([^>]*)>/g)) {
    const literal =
      /\bvariant\s*=\s*(?:"([^"]*)"|'([^']*)'|\{\s*"([^"]*)"\s*\})/.exec(
        match[1],
      );
    found.push(
      literal === null ? "?" : (literal[1] ?? literal[2] ?? literal[3]),
    );
  }
  return found;
}

describe("Badge in features/predictions", () => {
  it("Badge still offers exactly neutral, live and outline", () => {
    expect(existsSync(BADGE)).toBe(true);
    const union = /variant\s*:\s*([^;]+);/.exec(
      withoutComments(readFileSync(BADGE, "utf8")),
    );

    expect(union).not.toBeNull();
    const variants = [...(union?.[1] ?? "").matchAll(/"([^"]+)"/g)]
      .map((match) => match[1])
      .sort();
    expect(variants).toEqual(["live", "neutral", "outline"]);
  });

  it("uses Badge, with only the neutral and outline variants", () => {
    const used = shipped(PREDICTIONS_DIR).flatMap((file) =>
      badgeVariants(readFileSync(file, "utf8")).map((variant) => ({
        file,
        variant,
      })),
    );

    expect(used.length, "no <Badge> in features/predictions").toBeGreaterThan(
      0,
    );
    expect(
      used.filter(({ variant }) => !["neutral", "outline"].includes(variant)),
    ).toEqual([]);
  });

  it("reads the variant it finds (guards the sweep)", () => {
    expect(badgeVariants('<Badge variant="neutral">Locked</Badge>')).toEqual([
      "neutral",
    ]);
    expect(badgeVariants("<Badge variant='outline'>Won</Badge>")).toEqual([
      "outline",
    ]);
    expect(badgeVariants('<Badge variant={"live"}>Live</Badge>')).toEqual([
      "live",
    ]);
    expect(badgeVariants("<Badge variant={kind}>x</Badge>")).toEqual(["?"]);
    expect(badgeVariants('// <Badge variant="live">\nconst x = 1;')).toEqual(
      [],
    );
  });
});

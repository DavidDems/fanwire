/**
 * FRONTEND-066: the Rankings page's stylesheet,
 * `features/predictions/RankingsPage.module.css`, read from disk because
 * jsdom applies no styles (`verification.md` §1, `verification.md` §2a).
 *
 * The class names this file and `RankingsPage.test.tsx` share (the page test
 * checks each element carries `styles.<name>`):
 *
 * - `.current`: the viewer's loaded row (`aria-current="true"`). The shared
 *   current-row look (`features/games/Games.module.css`, `BoxScore`'s
 *   `?line=`): a tint, an inset rule and a bold name, never the tint alone
 *   (`wiki/CodeContext/FrontendUI/accessibility.md`: no state by colour alone).
 * - `.ghost`: "Our prediction", styled apart by a dashed rule and muted text.
 * - `.note`: a player cell's muted second line ("if it picked every game",
 *   "N more picks to qualify", the verify line).
 * - `.loadMore`: "Load more", full width.
 *
 * It also passes the shared scanner (`test/module-css.ts`: no raw colours,
 * no px font sizes), uses only `var(--color-…)` colour tokens, sets figures
 * in `tabular-nums`, and lets the table scroll in its region (`ScrollTable`
 * imports no stylesheet: the caller's class sets `overflow-x: auto`).
 */
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import {
  SRC_DIR,
  allBlocks,
  normaliseValue,
  parseCss,
  selectors,
  type CssBlock,
} from "../../test/css";
import { moduleCssViolations } from "../../test/module-css";

const FILE = join(
  SRC_DIR,
  "features",
  "predictions",
  "RankingsPage.module.css",
);

function css(): string {
  expect(
    existsSync(FILE),
    "features/predictions/RankingsPage.module.css must exist",
  ).toBe(true);
  return readFileSync(FILE, "utf8");
}

function rules(): CssBlock[] {
  return allBlocks(parseCss(css()));
}

/** The rules any of whose selectors names `.className` (not `.classNameX`). */
function rulesFor(className: string): CssBlock[] {
  const pattern = new RegExp(`\\.${className}(?![\\w-])`);
  return rules().filter((rule) =>
    selectors(rule).some((selector) => pattern.test(selector)),
  );
}

function sets(
  blocks: CssBlock[],
  property: RegExp,
  value: RegExp = /./,
): boolean {
  return blocks.some((rule) =>
    rule.declarations.some(
      (declaration) =>
        property.test(declaration.property) &&
        value.test(normaliseValue(declaration.value)),
    ),
  );
}

const TOKEN = /var\(--color-[\w-]+\)/;
const MUTED = /^var\(--color-text-muted\)$/;
const BOLD = /^(bold|[6-9]00|var\(--font-weight-(bold|semibold)\))$/;

describe("features/predictions/RankingsPage.module.css", () => {
  it("exists and passes the shared scanner (colour tokens only, no px font sizes)", () => {
    expect(moduleCssViolations(css())).toEqual([]);
  });

  it("uses no colour but a var(--color-…) token (alone or mixed with transparent)", () => {
    const colours = rules().flatMap((rule) =>
      rule.declarations
        .filter((declaration) =>
          /^(color|background(-color)?|border(-\w+)*-color|outline-color|fill|stroke)$/.test(
            declaration.property,
          ),
        )
        .map((declaration) => normaliseValue(declaration.value)),
    );

    for (const value of colours)
      expect(value).toMatch(
        /^var\(--color-[\w-]+\)$|^(transparent|inherit|currentcolor)$|^color-mix\(in srgb, var\(--color-[\w-]+\) ?\d+%, (transparent|var\(--color-[\w-]+\))\)$/i,
      );
  });

  it("sets the figures in tabular figures", () => {
    expect(sets(rules(), /^font-variant-numeric$/, /\btabular-nums\b/)).toBe(
      true,
    );
  });

  it("lets the table scroll inside its region: overflow-x: auto", () => {
    expect(sets(rules(), /^overflow(-x)?$/, /^auto\b/)).toBe(true);
  });

  describe("the viewer's loaded row (.current): tint, inset rule and bold, never the tint alone", () => {
    it("tints the row with a colour token", () => {
      expect(sets(rulesFor("current"), /^background(-color)?$/, TOKEN)).toBe(
        true,
      );
    });

    it("draws a rule: an inset box-shadow or a border in a colour token", () => {
      const insetShadow = sets(
        rulesFor("current"),
        /^box-shadow$/,
        /\binset\b.*var\(--color-[\w-]+\)/,
      );
      const border = sets(
        rulesFor("current"),
        /^border(-(inline|block)(-(start|end))?|-(left|right|top|bottom))?$/,
        /\bsolid\b.*var\(--color-[\w-]+\)|var\(--color-[\w-]+\).*\bsolid\b/,
      );
      expect(insetShadow || border).toBe(true);
    });

    it("sets the name bold", () => {
      expect(sets(rulesFor("current"), /^font-weight$/, BOLD)).toBe(true);
    });
  });

  describe("our prediction's row (.ghost): a dashed rule and muted text", () => {
    it("draws a dashed rule", () => {
      expect(sets(rulesFor("ghost"), /^border(-[\w-]+)?$/, /\bdashed\b/)).toBe(
        true,
      );
    });

    it("mutes its text", () => {
      expect(sets(rulesFor("ghost"), /^color$/, MUTED)).toBe(true);
    });
  });

  it("mutes a player cell's second line (.note)", () => {
    expect(sets(rulesFor("note"), /^color$/, MUTED)).toBe(true);
  });

  it("makes Load more full width (.loadMore)", () => {
    expect(sets(rulesFor("loadMore"), /^(inline-size|width)$/, /^100%$/)).toBe(
      true,
    );
  });
});

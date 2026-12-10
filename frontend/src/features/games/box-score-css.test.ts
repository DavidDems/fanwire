/**
 * FRONTEND-074 (UI review F18, item 6): the box score's rules, read from
 * `features/games/Games.module.css`, because jsdom applies no styles
 * (`verification.md`). `box-score-rows.test.tsx` pins which cells carry which
 * class; this file pins what the classes do.
 *
 * Mobile first, as FRONTEND-080's Seasons split is
 * (`features/stats/seasons-feedback-css.test.ts`), with no `max-width` query:
 *
 * - `.wideOnly` (the FG, 3PT, FT, TO, STL, BLK and PF cells) is
 *   `display: none` in exactly one top-level rule, and `display: table-cell`
 *   inside exactly `@media (min-width: 40rem)`, and in no other rule.
 * - `.wideOnlyRow` (the Percentages row) is `display: none` in exactly one
 *   top-level rule, and `display: table-row` inside exactly
 *   `@media (min-width: 40rem)`, and in no other rule.
 * - `.postLink` (signed in, the one sanctioned second control) sits above the
 *   row's stretched link: `position: relative` and a `z-index` of 1 or more,
 *   with its own target at least 24 px tall (`min-height` or
 *   `min-block-size`, a token or a length, resolved against `tokens.css`),
 *   and never `color: var(--color-link)` (it sits on the row's hover fill).
 * - `.position`, the starter's muted second line, is `display: block`.
 * - The scroll hint's rule (`.scrollHint`) is gone with the hint.
 */
import { describe, expect, it } from "vitest";

import {
  isAtRule,
  parseCss,
  readSrcFile,
  resolveValue,
  rootCustomProperties,
  selectors,
  type CssBlock,
} from "../../test/css";
import { declared, lastCompoundClasses } from "../../test/module-css";

const FILE = "features/games/Games.module.css";
const WIDE_UP = /^@media\s*\(\s*min-width\s*:\s*40rem\s*\)$/i;

interface Placed {
  block: CssBlock;
  /** The enclosing at-rules' preludes, outermost first. */
  within: string[];
}

/** Every style rule at every depth, with the at-rules it sits in. */
function styleRules(blocks: CssBlock[], within: string[] = []): Placed[] {
  return blocks.flatMap((block) =>
    isAtRule(block)
      ? styleRules(block.children, [...within, block.prelude])
      : [{ block, within }, ...styleRules(block.children, within)],
  );
}

function allRules(): Placed[] {
  return styleRules(parseCss(readSrcFile(FILE)));
}

/** The rules whose some selector's last compound carries `.name`. */
function rulesFor(name: string): Placed[] {
  return allRules().filter(({ block }) =>
    selectors(block).some((selector) =>
      lastCompoundClasses(selector).includes(name),
    ),
  );
}

/** A length in rem: `1.5rem`, `24px` (at 16 px a rem), else NaN. */
function rem(value: string): number {
  const match = /^(\d*\.?\d+)(rem|px)$/.exec(value.trim());
  if (match === null) return Number.NaN;
  return match[2] === "px" ? Number(match[1]) / 16 : Number(match[1]);
}

function expectSplit(name: string, shown: string): void {
  const rules = rulesFor(name);
  const top = rules.filter(({ within }) => within.length === 0);
  const wide = rules.filter(({ within }) => within.length > 0);

  expect(top, `one top-level .${name} rule`).toHaveLength(1);
  expect(declared(top[0].block, "display")).toBe("none");
  expect(wide.length, `.${name} has a 40rem rule`).toBeGreaterThan(0);
  for (const { block, within } of wide) {
    expect(within, `${block.prelude} sits in one media block`).toHaveLength(1);
    expect(within[0]).toMatch(WIDE_UP);
    expect(declared(block, "display")).toBe(shown);
  }
}

describe("Games.module.css splits the box score at 40rem (F18)", () => {
  it("reads rules from the file (not vacuously green)", () => {
    expect(allRules().length).toBeGreaterThan(10);
  });

  it("hides .wideOnly by default and shows it as a cell from 40rem up, and nowhere else", () => {
    expectSplit("wideOnly", "table-cell");
  });

  it("hides .wideOnlyRow by default and shows it as a row from 40rem up, and nowhere else", () => {
    expectSplit("wideOnlyRow", "table-row");
  });

  it("uses no max-width query for the split", () => {
    const placed = [...rulesFor("wideOnly"), ...rulesFor("wideOnlyRow")];

    expect(placed.length).toBeGreaterThan(0);
    for (const { within } of placed)
      for (const prelude of within) expect(prelude).not.toMatch(/max-width/i);
  });
});

describe("the Post link sits above the stretched row link", () => {
  const tokens = rootCustomProperties(
    parseCss(readSrcFile("styles/tokens.css")),
  );

  /** The last value any top-level `.postLink` rule gives `property`. */
  function postLink(property: string): string | undefined {
    return rulesFor("postLink")
      .filter(
        ({ within, block }) => within.length === 0 && !/:/.test(block.prelude),
      )
      .map(({ block }) => declared(block, property))
      .filter((value): value is string => value !== undefined)
      .pop();
  }

  it("is position: relative with a z-index of 1 or more", () => {
    expect(postLink("position")).toBe("relative");
    const zIndex = Number(postLink("z-index"));
    expect(Number.isInteger(zIndex) && zIndex >= 1, `z-index ${zIndex}`).toBe(
      true,
    );
  });

  it("has its own target at least 24 px tall", () => {
    const height = postLink("min-height") ?? postLink("min-block-size");
    expect(height, ".postLink sets min-height or min-block-size").toBeDefined();
    const resolved = resolveValue(height ?? "", tokens, null);
    expect(rem(resolved), `${height} → ${resolved}`).toBeGreaterThanOrEqual(
      1.5,
    );
  });

  it("is never the link colour, which fails on the row's hover fill", () => {
    for (const { block } of rulesFor("postLink"))
      expect(declared(block, "color") ?? "").not.toMatch(/--color-link\b/);
  });
});

describe("the player cell and the scroll hint", () => {
  it("puts the starter's position on its own line", () => {
    const rules = rulesFor("position").filter(
      ({ within }) => within.length === 0,
    );

    expect(rules.length, "a .position rule").toBeGreaterThan(0);
    expect(
      rules.some(({ block }) => declared(block, "display") === "block"),
    ).toBe(true);
  });

  it("has no .scrollHint rule left", () => {
    expect(rulesFor("scrollHint")).toEqual([]);
  });
});

/**
 * FRONTEND-080 (item 2): the standings' width split, read from
 * `components/stats-nav/StatsNav.module.css`, because jsdom applies no
 * styles (`verification.md`). `seasons-feedback.test.tsx` pins which cells
 * carry which class; this file pins what the classes do.
 *
 * Mobile first, as the file's other rules are (`records-grid.test.ts`
 * forbids a `max-width` query here):
 *
 * - `.wideOnly` (the W, L and PCT cells) is `display: none` at the top level,
 *   and `display: table-cell` inside exactly `@media (min-width: 40rem)`: a
 *   phone never reads them.
 * - `.narrowOnly` (the W–L cells) has no top-level rule, and is
 *   `display: none` inside exactly `@media (min-width: 40rem)`: a desktop
 *   never reads W–L.
 * - No other rule names either class, so at every width exactly one of the
 *   two sets is shown. 40rem is the breakpoint the file already uses.
 *
 * A hidden cell is `display: none`, so a screen reader hears only the shown
 * columns too.
 */
import { describe, expect, it } from "vitest";

import {
  isAtRule,
  parseCss,
  readSrcFile,
  selectors,
  type CssBlock,
} from "../../test/css";
import { declared, lastCompoundClasses } from "../../test/module-css";

const FILE = "components/stats-nav/StatsNav.module.css";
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

/** The rules whose some selector's last compound carries `.name`. */
function rulesFor(name: string): Placed[] {
  return styleRules(parseCss(readSrcFile(FILE))).filter(({ block }) =>
    selectors(block).some((selector) =>
      lastCompoundClasses(selector).includes(name),
    ),
  );
}

describe("StatsNav.module.css splits the standings at 40rem", () => {
  it("reads rules from the file (not vacuously green)", () => {
    expect(styleRules(parseCss(readSrcFile(FILE))).length).toBeGreaterThan(10);
  });

  it("hides .narrowOnly from 40rem up, and nowhere else", () => {
    const rules = rulesFor("narrowOnly");

    expect(rules.length, ".narrowOnly has a rule").toBeGreaterThan(0);
    for (const { block, within } of rules) {
      expect(within, `${block.prelude} sits in one media block`).toHaveLength(
        1,
      );
      expect(within[0]).toMatch(WIDE_UP);
      expect(declared(block, "display")).toBe("none");
    }
  });

  it("hides .wideOnly by default and shows it as a cell from 40rem up, and nowhere else", () => {
    const rules = rulesFor("wideOnly");
    const top = rules.filter(({ within }) => within.length === 0);
    const wide = rules.filter(({ within }) => within.length > 0);

    expect(top, "one top-level .wideOnly rule").toHaveLength(1);
    expect(declared(top[0].block, "display")).toBe("none");
    expect(wide.length, ".wideOnly has a 40rem rule").toBeGreaterThan(0);
    for (const { block, within } of wide) {
      expect(within, `${block.prelude} sits in one media block`).toHaveLength(
        1,
      );
      expect(within[0]).toMatch(WIDE_UP);
      expect(declared(block, "display")).toBe("table-cell");
    }
  });

  it("uses no max-width query for the split", () => {
    const placed = [...rulesFor("wideOnly"), ...rulesFor("narrowOnly")];

    for (const { within } of placed)
      for (const prelude of within) expect(prelude).not.toMatch(/max-width/i);
  });
});

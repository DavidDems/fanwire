/**
 * FRONTEND-067: the "Your picks" stylesheet, `features/predictions/
 * YourPicks.module.css`, read from disk because jsdom applies no styles
 * (`verification.md` §1, `verification.md` §2a). That the list applies these
 * classes is `your-picks.test.tsx`'s (it finds `li.row`, the `.points` value
 * and the `.loadMore` button).
 *
 * - It passes the shared scanner: colours only through `var(--color-…)`, no
 *   px font sizes.
 * - **Dividers between rows**: a top-level rule on `.row` (or `.row + .row`,
 *   `.row:not(:first-child)`, …) sets a top or bottom border (`border-top`,
 *   `border-bottom`, `border-block-start`, `border-block-end`, or their
 *   `-color`) through `var(--color-border…)`.
 * - **Tabular figures**: a rule on `.points` sets `font-variant-numeric:
 *   tabular-nums`.
 * - **Load more is full width**: a rule on `.loadMore` sets `width` or
 *   `inline-size` to 100%.
 */
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import {
  SRC_DIR,
  isAtRule,
  normaliseValue,
  parseCss,
  selectors,
  type CssBlock,
} from "../../test/css";
import {
  lastCompoundClasses,
  moduleCssViolations,
} from "../../test/module-css";

const FILE = join(SRC_DIR, "features", "predictions", "YourPicks.module.css");

function css(): string {
  expect(
    existsSync(FILE),
    "features/predictions/YourPicks.module.css must exist",
  ).toBe(true);
  return readFileSync(FILE, "utf8");
}

function topLevelRules(): CssBlock[] {
  return parseCss(css()).filter((block) => !isAtRule(block));
}

/** Top-level rules one of whose selectors ends on an element with class `name`. */
function rulesFor(name: string): CssBlock[] {
  return topLevelRules().filter((rule) =>
    selectors(rule).some((selector) =>
      lastCompoundClasses(selector).includes(name),
    ),
  );
}

function values(rules: CssBlock[], property: RegExp): string[] {
  return rules.flatMap((rule) =>
    rule.declarations
      .filter((declaration) => property.test(declaration.property))
      .map((declaration) => normaliseValue(declaration.value)),
  );
}

describe("features/predictions/YourPicks.module.css", () => {
  it("exists and passes the shared scanner (colour tokens only, no px font sizes)", () => {
    expect(moduleCssViolations(css())).toEqual([]);
  });

  it("draws a divider between rows (.row) in var(--color-border…)", () => {
    const rows = rulesFor("row");
    const borders = values(
      rows,
      /^border-(top|bottom|block-start|block-end)(-color)?$/,
    );

    expect(rows.length, "no top-level rule on .row").toBeGreaterThan(0);
    expect(
      borders.some((value) => /var\(--color-border[\w-]*\)/.test(value)),
      `the rows' top/bottom borders are ${JSON.stringify(borders)}`,
    ).toBe(true);
  });

  it("sets tabular figures on the value (.points)", () => {
    const points = rulesFor("points");

    expect(points.length, "no top-level rule on .points").toBeGreaterThan(0);
    expect(
      values(points, /^font-variant-numeric$/).some((value) =>
        /\btabular-nums\b/.test(value),
      ),
    ).toBe(true);
  });

  it("makes Load more full width (.loadMore)", () => {
    const loadMore = rulesFor("loadMore");

    expect(loadMore.length, "no top-level rule on .loadMore").toBeGreaterThan(
      0,
    );
    expect(values(loadMore, /^(width|inline-size)$/)).toContain("100%");
  });

  it("finds a rule on a class however the selector ends (guards the sweep)", () => {
    expect(lastCompoundClasses(".list .row + .row")).toEqual(["row"]);
    expect(lastCompoundClasses(".row:not(:first-child)")).toEqual(["row"]);
    expect(lastCompoundClasses(".row .points")).toEqual(["points"]);
  });
});

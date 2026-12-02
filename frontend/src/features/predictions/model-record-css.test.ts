/**
 * FRONTEND-063: the record page's stylesheet,
 * `features/predictions/ModelRecordPage.module.css`, read from disk because
 * jsdom applies no styles (`verification.md` §1, `verification.md` §2a).
 *
 * - It passes the shared scanner: colours only through `var(--color-…)`, no
 *   px font sizes.
 * - **Tabular figures**: some rule sets `font-variant-numeric: tabular-nums`.
 * - **The tables scroll in their own regions** (A9): `ScrollTable` imports no
 *   stylesheet, the caller passes the region's class, so some rule in this
 *   file sets `overflow-x: auto` (or `overflow: auto`). Which element carries
 *   it is the browser checklist's, at 360 px.
 * - Animates nothing.
 */
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import {
  SRC_DIR,
  allBlocks,
  normaliseValue,
  parseCss,
  type CssBlock,
} from "../../test/css";
import { moduleCssViolations } from "../../test/module-css";

const FILE = join(
  SRC_DIR,
  "features",
  "predictions",
  "ModelRecordPage.module.css",
);

function css(): string {
  expect(
    existsSync(FILE),
    "features/predictions/ModelRecordPage.module.css must exist",
  ).toBe(true);
  return readFileSync(FILE, "utf8");
}

function rules(): CssBlock[] {
  return allBlocks(parseCss(css()));
}

function sets(property: RegExp, value: RegExp): boolean {
  return rules().some((rule) =>
    rule.declarations.some(
      (declaration) =>
        property.test(declaration.property) &&
        value.test(normaliseValue(declaration.value)),
    ),
  );
}

describe("features/predictions/ModelRecordPage.module.css", () => {
  it("exists and passes the shared scanner (colour tokens only, no px font sizes)", () => {
    expect(moduleCssViolations(css())).toEqual([]);
  });

  it("uses no colour but a var(--color-…) token", () => {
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
        /^var\(--color-[\w-]+\)$|^(transparent|inherit|currentcolor)$/i,
      );
  });

  it("sets the figures in tabular figures", () => {
    expect(sets(/^font-variant-numeric$/, /\btabular-nums\b/)).toBe(true);
  });

  it("lets the tables scroll inside their regions: overflow-x: auto", () => {
    expect(sets(/^overflow(-x)?$/, /^auto\b/i)).toBe(true);
  });

  it("animates nothing", () => {
    expect(sets(/^(transition|animation)(-|$)/, /./)).toBe(false);
  });
});

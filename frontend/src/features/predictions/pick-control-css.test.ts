/**
 * FRONTEND-064: the pick control's stylesheet, `features/predictions/
 * PickControl.module.css`, read from disk because jsdom applies no styles
 * (`verification.md` §1, `verification.md` §2a). That the control applies
 * these classes is `schedule-picks.test.tsx`'s (it finds the radios by role,
 * and this file pins the class it reads, `.radio`).
 *
 * - **Target size** (`accessibility.md` A6): a top-level rule on `.radio` sets
 *   `min-height`, `min-block-size`, `height` or `block-size` to
 *   `var(--target-min)`.
 * - **More than colour** (`accessibility.md` A7): a rule on
 *   `.radio[aria-checked="true"]` sets a 2 px border (`border` or
 *   `border-width`) and a heavier `font-weight` (600, 700, bold or a
 *   `--font-weight-semibold`/`--font-weight-bold` token).
 * - **Forced colours** (`accessibility.md` A20): inside `@media
 *   (forced-colors: active)`, a rule on the checked radio keeps a visible
 *   edge: a `border`/`outline` (or its colour) that is solid or names a
 *   system colour.
 *
 * The shared raw-value scanner over every module in the folder is
 * `predictions-css.test.ts`'s.
 */
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import {
  SRC_DIR,
  allBlocks,
  isAtRule,
  mediaBlocks,
  normaliseValue,
  parseCss,
  selectors,
  type CssBlock,
} from "../../test/css";
import { lastCompoundClasses } from "../../test/module-css";

const FILE = join(SRC_DIR, "features", "predictions", "PickControl.module.css");
const FORCED = /forced-colors\s*:\s*active/i;
const CHECKED = /\[\s*aria-checked\s*=\s*["']?true["']?\s*\]/;

function blocks(): CssBlock[] {
  expect(
    existsSync(FILE),
    "features/predictions/PickControl.module.css must exist",
  ).toBe(true);
  return parseCss(readFileSync(FILE, "utf8"));
}

function topLevelRules(): CssBlock[] {
  return blocks().filter((block) => !isAtRule(block));
}

function forcedRules(): CssBlock[] {
  return mediaBlocks(blocks(), FORCED)
    .flatMap((media) => allBlocks(media.children))
    .filter((block) => !isAtRule(block));
}

/** Does one of the rule's selectors end on `.radio` (optionally only the checked one)? */
function onRadio(rule: CssBlock, checkedOnly: boolean): boolean {
  return selectors(rule).some((selector) => {
    const compounds = selector.trim().split(/\s*[\s>+~]\s*/);
    const last = compounds[compounds.length - 1] ?? "";
    return (
      lastCompoundClasses(selector).includes("radio") &&
      (!checkedOnly || CHECKED.test(last))
    );
  });
}

function values(rules: CssBlock[], property: RegExp): string[] {
  return rules.flatMap((rule) =>
    rule.declarations
      .filter((declaration) => property.test(declaration.property))
      .map((declaration) => normaliseValue(declaration.value)),
  );
}

describe("features/predictions/PickControl.module.css", () => {
  it("makes every radio at least --target-min tall (A6)", () => {
    const radios = topLevelRules().filter((rule) => onRadio(rule, false));

    expect(radios.length, "no top-level rule on .radio").toBeGreaterThan(0);
    expect(
      values(radios, /^(min-height|min-block-size|height|block-size)$/),
    ).toContain("var(--target-min)");
  });

  it("shows the checked radio with a 2 px border (A7)", () => {
    const checked = topLevelRules().filter((rule) => onRadio(rule, true));

    expect(
      checked.length,
      'no top-level rule on .radio[aria-checked="true"]',
    ).toBeGreaterThan(0);
    expect(
      values(checked, /^border(-width)?$/).some((value) =>
        /(^|\s)2px(\s|$)/.test(value),
      ),
      "the checked radio sets no 2px border",
    ).toBe(true);
  });

  it("shows the checked radio with a heavier weight (A7)", () => {
    const checked = topLevelRules().filter((rule) => onRadio(rule, true));
    const weights = values(checked, /^font-weight$/);

    expect(
      weights.some((value) =>
        /^(600|700|bold|var\(--font-weight-(semibold|bold)\))$/.test(value),
      ),
      `the checked radio's font-weight is ${JSON.stringify(weights)}`,
    ).toBe(true);
  });

  it("keeps the checked radio's edge under forced colours (A20)", () => {
    expect(mediaBlocks(blocks(), FORCED).length).toBeGreaterThan(0);
    const checked = forcedRules().filter((rule) => onRadio(rule, true));
    const edges = values(checked, /^(border|outline)(-color|-style|-width)?$/);

    expect(
      edges.some((value) =>
        /\bsolid\b|\b(highlight|canvastext|buttontext|selecteditem)\b/i.test(
          value,
        ),
      ),
      `the checked radio's forced-colours edge is ${JSON.stringify(edges)}`,
    ).toBe(true);
  });
});

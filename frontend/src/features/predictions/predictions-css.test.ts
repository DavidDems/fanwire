/**
 * FRONTEND-062: the forecast's stylesheet, `features/predictions/
 * Forecast.module.css`, read from disk because jsdom applies no styles
 * (`verification.md` §1, `verification.md` §2a). That the components apply these classes is
 * `GameForecast.test.tsx`'s and `schedule-predictions.test.tsx`'s.
 *
 * - Every `*.module.css` under `features/predictions/` passes the shared
 *   scanner: colours only through `var(--color-…)`, no px font sizes.
 * - **Tabular figures**: `.figure` sets `font-variant-numeric: tabular-nums`.
 * - **The bar is neutral** (ADR 0016: no team colour outside `TeamIcon`): the
 *   home part (`.home`) is `var(--color-text)`, the away part (`.away`)
 *   `var(--color-border-strong)`, with a gap between them on `.bar`; no
 *   `--team-` anywhere in the file; nothing animated.
 * - **Forced colours** (A20): backgrounds are dropped there, so under
 *   `@media (forced-colors: active)` the bar sets `forced-color-adjust: none`,
 *   the home part paints `CanvasText` and the away part `Canvas` with a
 *   `CanvasText` outline, so both parts stay visible.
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
  stripComments,
  type CssBlock,
} from "../../test/css";
import {
  lastCompoundClasses,
  moduleCssFiles,
  moduleCssViolations,
} from "../../test/module-css";

const PREDICTIONS_DIR = join(SRC_DIR, "features", "predictions");
const FILE = join(PREDICTIONS_DIR, "Forecast.module.css");
const FORCED = /forced-colors\s*:\s*active/i;

function css(): string {
  expect(
    existsSync(FILE),
    "features/predictions/Forecast.module.css must exist",
  ).toBe(true);
  return readFileSync(FILE, "utf8");
}

function blocks(): CssBlock[] {
  return parseCss(css());
}

/** Style rules outside every at-rule: the file's own, not a media override. */
function topLevelRules(): CssBlock[] {
  return blocks().filter((block) => !isAtRule(block));
}

/** Style rules inside a `@media (forced-colors: active)` block. */
function forcedRules(): CssBlock[] {
  return mediaBlocks(blocks(), FORCED)
    .flatMap((media) => allBlocks(media.children))
    .filter((block) => !isAtRule(block));
}

/** Does one of the rule's selectors end on an element with class `name`? */
function targets(rule: CssBlock, name: string): boolean {
  return selectors(rule).some((selector) =>
    lastCompoundClasses(selector).includes(name),
  );
}

/** Every value `rule` gives a property matching `property`, normalised. */
function values(rule: CssBlock, property: RegExp): string[] {
  return rule.declarations
    .filter((declaration) => property.test(declaration.property))
    .map((declaration) => normaliseValue(declaration.value));
}

function valuesFor(
  rules: CssBlock[],
  name: string,
  property: RegExp,
): string[] {
  return rules
    .filter((rule) => targets(rule, name))
    .flatMap((rule) => values(rule, property));
}

const BACKGROUND = /^background(-color)?$/;

describe("features/predictions/Forecast.module.css", () => {
  it("exists, and every module stylesheet in the folder passes the scanner", () => {
    css();
    const files = moduleCssFiles(PREDICTIONS_DIR);
    expect(files.length).toBeGreaterThan(0);
    const problems = files.flatMap((file) =>
      moduleCssViolations(readFileSync(file, "utf8")).map(
        (problem) => `${file}: ${problem}`,
      ),
    );

    expect(problems).toEqual([]);
  });

  it("sets the figures in tabular figures", () => {
    expect(
      valuesFor(topLevelRules(), "figure", /^font-variant-numeric$/),
    ).toContain("tabular-nums");
  });

  it("paints the home part --color-text and the away part --color-border-strong", () => {
    const rules = topLevelRules();

    expect([...new Set(valuesFor(rules, "home", BACKGROUND))]).toEqual([
      "var(--color-text)",
    ]);
    expect([...new Set(valuesFor(rules, "away", BACKGROUND))]).toEqual([
      "var(--color-border-strong)",
    ]);
  });

  it("puts a gap between the two parts", () => {
    const gaps = valuesFor(topLevelRules(), "bar", /^(column-)?gap$/);

    expect(gaps.length, ".bar sets no gap").toBeGreaterThan(0);
    for (const gap of gaps) expect(gap).not.toMatch(/^0(px|rem)?$/);
  });

  it("uses no team colour anywhere", () => {
    expect(stripComments(css())).not.toMatch(/--team-/);
  });

  it("animates nothing", () => {
    const motion = allBlocks(blocks()).flatMap((rule) =>
      values(rule, /^(transition|animation)(-|$)/),
    );

    expect(motion).toEqual([]);
  });
});

describe("forced colours keep both parts of the bar (A20)", () => {
  it("has a @media (forced-colors: active) block", () => {
    expect(mediaBlocks(blocks(), FORCED).length).toBeGreaterThan(0);
  });

  it("the bar opts out of the forced palette: forced-color-adjust: none", () => {
    const rules = forcedRules();
    const adjusted = ["bar", "home", "away"].filter((name) =>
      valuesFor(rules, name, /^forced-color-adjust$/).includes("none"),
    );

    expect(adjusted, "no bar rule sets forced-color-adjust: none").not.toEqual(
      [],
    );
  });

  it("paints the home part CanvasText", () => {
    expect(
      valuesFor(forcedRules(), "home", BACKGROUND).map((value) =>
        value.toLowerCase(),
      ),
    ).toContain("canvastext");
  });

  it("paints the away part Canvas, outlined in CanvasText", () => {
    const rules = forcedRules();

    expect(
      valuesFor(rules, "away", BACKGROUND).map((value) => value.toLowerCase()),
    ).toContain("canvas");
    const outline = [
      ...valuesFor(rules, "away", /^outline$/),
      ...valuesFor(rules, "away", /^border$/),
    ].map((value) => value.toLowerCase());
    expect(
      outline.some(
        (value) => /\bsolid\b/.test(value) && /\bcanvastext\b/.test(value),
      ),
      ".away has no solid CanvasText outline under forced colours",
    ).toBe(true);
  });
});

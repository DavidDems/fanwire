/**
 * FRONTEND-073: the player page's stylesheet, `Players.module.css`, read from
 * disk because jsdom applies no CSS (`verification.md` §2a). The behavioural
 * test (`player-page-order.test.tsx`) asserts these classes on the DOM
 * through the module's own export.
 *
 * The classes and rules this file pins:
 *
 * - `.wide`, a wide-only cell of the Stats table: `display: none` outside
 *   any at-rule (mobile first), and `display: table-cell` inside
 *   `@media (min-width: 40rem)`. No `max-width` media query anywhere.
 * - `.recentGames`, the recent games' list: `display: grid`, one column by
 *   default, and `grid-template-columns: repeat(2, minmax(0, 1fr))` inside
 *   `@media (min-width: 40rem)`. Its card link (`a` under `.recentGames`)
 *   is `color: var(--color-text)` with `text-decoration: none`.
 * - `.seasonFigure`: `--font-size-xl`, `--font-weight-semibold`,
 *   `tabular-nums`. `.seasonRank`: `--color-text-muted`.
 * - `.win` and `.loss`: the same declarations a team level's result card
 *   gives them in `components/stats-nav/StatsNav.module.css`.
 * - The chart's and "Load more games"' classes are gone.
 * - Tokens only: the shared raw-value scanner finds nothing.
 */
import { describe, expect, it } from "vitest";

import {
  isAtRule,
  mediaBlocks,
  normaliseValue,
  parseCss,
  readSrcFile,
  selectors,
  type CssBlock,
} from "../../test/css";
import { moduleCssViolations } from "../../test/module-css";

const PLAYERS = "features/players/Players.module.css";
const NAV = "components/stats-nav/StatsNav.module.css";
const WIDE_MEDIA = /min-width\s*:\s*40rem/;

function blocks(file: string): CssBlock[] {
  return parseCss(readSrcFile(file));
}

/** Style rules outside every at-rule. */
function topLevel(file: string): CssBlock[] {
  return blocks(file).filter((block) => !isAtRule(block));
}

/** Style rules inside a `@media (min-width: 40rem)`. */
function wideRules(file: string): CssBlock[] {
  return mediaBlocks(blocks(file), WIDE_MEDIA).flatMap((media) =>
    media.children.filter((block) => !isAtRule(block)),
  );
}

function lastValue(rule: CssBlock, property: string): string | undefined {
  const found = rule.declarations.filter((d) => d.property === property);
  return found.length === 0
    ? undefined
    : normaliseValue(found[found.length - 1].value);
}

/** The compounds of a selector, split on combinators outside parentheses. */
function compounds(selector: string): string[] {
  const parts: string[] = [];
  let depth = 0;
  let current = "";
  for (const character of selector) {
    if (character === "(") depth += 1;
    if (character === ")") depth -= 1;
    if (depth === 0 && /[\s>+~]/.test(character)) {
      if (current !== "") parts.push(current);
      current = "";
      continue;
    }
    current += character;
  }
  if (current !== "") parts.push(current);
  return parts;
}

function hasClass(selector: string, name: string): boolean {
  return new RegExp(`\\.${name}(?![\\w-])`).test(selector);
}

/** Rules one of whose selectors ends in `.name` (the class's own rules). */
function rulesFor(rules: CssBlock[], name: string): CssBlock[] {
  return rules.filter((rule) =>
    selectors(rule).some((selector) => {
      const parts = compounds(selector);
      return hasClass(parts[parts.length - 1] ?? "", name);
    }),
  );
}

function declares(rules: CssBlock[], property: string, value: string): boolean {
  return rules.some((rule) => lastValue(rule, property) === value);
}

/** Every declaration the top-level rules selecting exactly `.name` make, merged in order. */
function ownDeclarations(file: string, name: string): Record<string, string> {
  const merged: Record<string, string> = {};
  for (const rule of topLevel(file))
    if (selectors(rule).includes(`.${name}`))
      for (const { property, value } of rule.declarations)
        merged[property] = normaliseValue(value);
  return merged;
}

describe("Players.module.css", () => {
  it("passes the shared raw-value scanner (tokens only)", () => {
    expect(moduleCssViolations(readSrcFile(PLAYERS))).toEqual([]);
  });

  it("is mobile first: no max-width media query", () => {
    const media = blocks(PLAYERS).filter((block) =>
      /^@media\b/i.test(block.prelude),
    );
    for (const block of media) expect(block.prelude).not.toMatch(/max-width/i);
  });

  it("hides a wide-only cell by default", () => {
    const own = rulesFor(topLevel(PLAYERS), "wide");
    expect(own.length, "a top-level .wide rule").toBeGreaterThan(0);
    expect(declares(own, "display", "none")).toBe(true);
  });

  it("shows a wide-only cell as a table cell from 40rem", () => {
    const own = rulesFor(wideRules(PLAYERS), "wide");
    expect(
      own.length,
      "a .wide rule in @media (min-width: 40rem)",
    ).toBeGreaterThan(0);
    expect(declares(own, "display", "table-cell")).toBe(true);
  });

  it("lays the recent games out as a grid, one column by default", () => {
    const own = rulesFor(topLevel(PLAYERS), "recentGames");
    expect(own.length, "a top-level .recentGames rule").toBeGreaterThan(0);
    expect(declares(own, "display", "grid")).toBe(true);
    for (const rule of own)
      expect(lastValue(rule, "grid-template-columns") ?? "").not.toMatch(
        /repeat\(\s*2/,
      );
  });

  it("gives the recent games two columns from 40rem", () => {
    const own = rulesFor(wideRules(PLAYERS), "recentGames");
    expect(
      own.length,
      "a .recentGames rule in @media (min-width: 40rem)",
    ).toBeGreaterThan(0);
    expect(
      declares(own, "grid-template-columns", "repeat(2, minmax(0, 1fr))"),
    ).toBe(true);
  });

  it("draws a recent game's card link in the text colour with no underline", () => {
    const links = topLevel(PLAYERS).filter((rule) =>
      selectors(rule).some((selector) => {
        const parts = compounds(selector);
        const last = parts[parts.length - 1] ?? "";
        return (
          parts.slice(0, -1).some((part) => hasClass(part, "recentGames")) &&
          /(^|[(,\s])a(?![\w-])/.test(last) &&
          !/::?(after|before)|:(hover|focus)/.test(last)
        );
      }),
    );
    expect(
      links.length,
      "a rule for the card's link under .recentGames",
    ).toBeGreaterThan(0);
    expect(declares(links, "color", "var(--color-text)")).toBe(true);
    expect(
      declares(links, "text-decoration", "none") ||
        declares(links, "text-decoration-line", "none"),
    ).toBe(true);
  });

  it("makes a season figure large, semibold and tabular", () => {
    const own = rulesFor(topLevel(PLAYERS), "seasonFigure");
    expect(own.length, "a .seasonFigure rule").toBeGreaterThan(0);
    expect(declares(own, "font-size", "var(--font-size-xl)")).toBe(true);
    expect(declares(own, "font-weight", "var(--font-weight-semibold)")).toBe(
      true,
    );
    expect(declares(own, "font-variant-numeric", "tabular-nums")).toBe(true);
  });

  it("mutes a season figure's rank", () => {
    const own = rulesFor(topLevel(PLAYERS), "seasonRank");
    expect(own.length, "a .seasonRank rule").toBeGreaterThan(0);
    expect(declares(own, "color", "var(--color-text-muted)")).toBe(true);
  });

  it.each(["win", "loss"])(
    "styles .%s as a team level's result card does",
    (name) => {
      const theirs = ownDeclarations(NAV, name);
      expect(Object.keys(theirs).length, `StatsNav's .${name}`).toBeGreaterThan(
        0,
      );
      expect(ownDeclarations(PLAYERS, name)).toEqual(theirs);
    },
  );

  it("keeps none of the chart's or Load more's classes", () => {
    const css = readSrcFile(PLAYERS);
    for (const gone of [
      "chart",
      "chartSvg",
      "chartGrid",
      "chartAxis",
      "chartLine",
      "chartPoint",
      "chartNote",
      "more",
    ])
      expect(css, `.${gone}`).not.toMatch(new RegExp(`\\.${gone}(?![\\w-])`));
  });
});

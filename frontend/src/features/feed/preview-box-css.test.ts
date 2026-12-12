/**
 * FRONTEND-078 (UI review F24, the box link): each stats preview's box is one
 * link. Static over `previews/Previews.module.css` (`verification.md` §2a):
 * jsdom applies no CSS, so the rules are read from the file with
 * `test/css.ts`'s parser.
 *
 * - The box (`.preview`) is `position: relative`, and the headline link has an
 *   `::after` at `inset: 0`, so the whole box is the hit area and one tab stop.
 * - The headline link's text is `--color-text`, semibold, and never
 *   underlined: a rule on it sets `text-decoration: none`, and no rule in the
 *   file draws an underline in any state.
 * - On `:hover`, and while its link shows keyboard focus
 *   (`:has(a:focus-visible)`), the box's border is `--color-border-strong`
 *   and its fill `--color-surface`. Not `:focus-within`: closing a detail
 *   opened from the box returns focus to its link, and the box would stay
 *   lit after a mouse click until something else took focus.
 * - The period table's `.period*` rules are gone with `PeriodScores`.
 *
 * Rules are matched by selector, whatever their order or grouping; nested
 * rules (`&:hover`) are resolved against their parent first.
 */
import { describe, expect, it } from "vitest";

import {
  isAtRule,
  normaliseValue,
  parseCss,
  readSrcFile,
  selectors,
  type CssBlock,
} from "../../test/css";

const FILE = "features/feed/previews/Previews.module.css";

interface Rule {
  selector: string;
  block: CssBlock;
}

/** Splits `text` on top-level commas (not inside parentheses). */
function splitList(text: string): string[] {
  const parts: string[] = [];
  let depth = 0;
  let current = "";
  for (const character of text) {
    if (character === "(") depth += 1;
    if (character === ")") depth -= 1;
    if (depth === 0 && character === ",") {
      parts.push(current.trim());
      current = "";
    } else current += character;
  }
  parts.push(current.trim());
  return parts.filter((part) => part !== "");
}

/** Every style rule, one entry per full selector, nesting resolved. */
function flatRules(blocks: CssBlock[], parents: string[] = [""]): Rule[] {
  return blocks.flatMap((block) => {
    if (isAtRule(block)) return flatRules(block.children, parents);
    const own = selectors(block).flatMap((child) =>
      parents.map((parent) => {
        if (parent === "") return child;
        return child.includes("&")
          ? child.replace(/&/g, parent)
          : `${parent} ${child}`;
      }),
    );
    return [
      ...own.map((selector) => ({
        selector: selector.replace(/\s+/g, " ").trim(),
        block,
      })),
      ...flatRules(block.children, own),
    ];
  });
}

/** The last declared value of `property` in `block`, normalised. */
function declared(block: CssBlock, property: string): string | undefined {
  const found = [...block.declarations]
    .reverse()
    .find((declaration) => declaration.property === property);
  return found === undefined ? undefined : normaliseValue(found.value);
}

/** `:is(x, y)` / `:where(x, y)` written out as its alternatives. */
function expand(selector: string): string[] {
  const match = /:(?:is|where)\(/.exec(selector);
  if (match === null) return [selector];
  const start = match.index + match[0].length;
  let depth = 1;
  let end = start;
  while (end < selector.length && depth > 0) {
    if (selector[end] === "(") depth += 1;
    if (selector[end] === ")") depth -= 1;
    end += 1;
  }
  const head = selector.slice(0, match.index);
  const tail = selector.slice(end);
  return splitList(selector.slice(start, end - 1)).flatMap((member) =>
    expand(`${head}${member}${tail}`),
  );
}

const rules = flatRules(parseCss(readSrcFile(FILE))).flatMap((rule) =>
  expand(rule.selector).map((selector) => ({ ...rule, selector })),
);

function rulesFor(test: (selector: string) => boolean): Rule[] {
  return rules.filter((rule) => test(rule.selector));
}

/** Any of `rules` declares `property` (one of several spellings) as `value`. */
function anyDeclares(
  found: Rule[],
  properties: string[],
  value: RegExp,
): boolean {
  return found.some((rule) =>
    properties.some((property) =>
      value.test(declared(rule.block, property) ?? ""),
    ),
  );
}

/**
 * The selector reaches the headline's link: `.headline a` (in any state), or
 * a class of its own on the link (`.headlineLink`), or `a.headline`.
 */
function isHeadlineLink(selector: string): boolean {
  const base = selector.replace(/::?[\w-]+(\([^)]*\))?/g, "");
  return (
    /\.headline\s+a$/.test(base) ||
    /\.headline[\w-]+$/.test(base) ||
    /(^|\s)a\.headline$/.test(base)
  );
}

/**
 * The box itself in `state`: `.preview:hover`,
 * `.preview:has(a:focus-visible)`.
 */
function isBoxIn(state: string): (selector: string) => boolean {
  const escaped = state.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return (selector) =>
    new RegExp(`^\\.preview(?![\\w-])\\S*:${escaped}(?![\\w-])`).test(
      selector,
    ) && !/[\s>+~]/.test(selector.replace(/\([^)]*\)/g, ""));
}

describe("Previews.module.css: the box is one link (F24)", () => {
  it("makes the box the positioning context", () => {
    const box = rulesFor((selector) => selector === ".preview");

    expect(box.length, "a .preview rule").toBeGreaterThan(0);
    expect(anyDeclares(box, ["position"], /^relative$/)).toBe(true);
  });

  it("stretches the headline link over the box with an ::after at inset: 0", () => {
    const after = rulesFor(
      (selector) =>
        /::after$/.test(selector) &&
        isHeadlineLink(selector.replace(/::after$/, "")),
    );

    expect(
      after.map((rule) => rule.selector),
      "a ::after on the headline link",
    ).not.toEqual([]);
    expect(anyDeclares(after, ["inset"], /^0(px)?$/)).toBe(true);
    expect(anyDeclares(after, ["position"], /^absolute$/)).toBe(true);
    expect(anyDeclares(after, ["content"], /^(""|'')$/)).toBe(true);
  });

  it("writes the headline link in --color-text, semibold", () => {
    const link = rulesFor(isHeadlineLink);
    const headline = rulesFor(
      (selector) => selector === ".headline" || isHeadlineLink(selector),
    );

    expect(anyDeclares(link, ["color"], /^var\(--color-text\)$/)).toBe(true);
    expect(
      anyDeclares(
        headline,
        ["font-weight"],
        /^(var\(--font-weight-semibold\)|600)$/,
      ),
    ).toBe(true);
  });

  it("never underlines the headline, in any state", () => {
    const link = rulesFor(isHeadlineLink);

    expect(
      anyDeclares(link, ["text-decoration", "text-decoration-line"], /^none$/),
    ).toBe(true);
    const underlining = rules
      .filter((rule) =>
        ["text-decoration", "text-decoration-line"].some((property) =>
          /\bunderline\b/.test(declared(rule.block, property) ?? ""),
        ),
      )
      .map((rule) => rule.selector);
    expect(underlining).toEqual([]);
  });

  it("does not light the box on :focus-within, which a mouse click leaves behind", () => {
    expect(
      rules
        .map((rule) => rule.selector)
        .filter((selector) =>
          /^\.preview(?![\w-]).*:focus-within/.test(selector),
        ),
    ).toEqual([]);
  });

  it.each(["hover", "has(a:focus-visible)"])(
    "on :%s, borders the box in --color-border-strong and fills it with --color-surface",
    (state) => {
      const box = rulesFor(isBoxIn(state));

      expect(
        box.length,
        `a .preview:${state} rule (have: ${rules
          .map((rule) => rule.selector)
          .join(" | ")})`,
      ).toBeGreaterThan(0);
      expect(
        anyDeclares(
          box,
          ["border-color", "border"],
          /var\(--color-border-strong\)/,
        ),
      ).toBe(true);
      expect(
        anyDeclares(
          box,
          ["background-color", "background"],
          /^var\(--color-surface\)$/,
        ),
      ).toBe(true);
    },
  );

  it("has no .period* rules left", () => {
    expect(
      rules
        .map((rule) => rule.selector)
        .filter((selector) => /\.period/.test(selector)),
    ).toEqual([]);
  });
});

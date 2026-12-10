/**
 * FRONTEND-070 (UI review F2): the shared stat row's table form,
 * `components/ui/StatRow.module.css`, read from disk because jsdom applies no
 * CSS (`verification.md` §2a). Standings use it now; a record level (071), the
 * leader dialog (072), the game log (073) and the box score (074) reuse it.
 *
 * The class names this file pins (the behavioural tests assert them on the
 * DOM through the module's own export):
 *
 * - `.row`, on the `tr`: `position: relative`, so the control's `::after`
 *   is stretched over the row;
 * - `.tall`, the modifier on a `tr` with a muted second line.
 *
 * The rules, each read from the file:
 *
 * - the row is `position: relative`;
 * - its `th` and `td` are `height: 3rem` (48 px; a cell grows with its
 *   content, so this is the row's minimum), `3.5rem` with `.tall`;
 * - the row's one control, an `a` or a `button`, is `color: var(--color-text)`
 *   and `text-decoration: none`, and no rule gives it another colour or
 *   decoration in any state (dark `--color-link` must never sit on
 *   `--color-surface-muted`, `accessibility.md`);
 * - that control's `::after`, for `a` and `button` alike (the compose picker's
 *   `LevelLink` is a button), has `content`, `position: absolute` and
 *   `inset: 0` (or the four offsets 0): the whole row is its hit area and it
 *   stays one tab stop;
 * - `.row:hover` and `.row:focus-within` fill the row with
 *   `var(--color-surface-muted)`;
 * - focus keeps the standard ring: no `outline: none` or `outline: 0`
 *   anywhere in the file, so base.css's `:focus-visible` outline draws it;
 * - figure cells (`.figure`, or the row's `td`) are `text-align: right` with
 *   `font-variant-numeric: tabular-nums`;
 * - tokens only: the shared raw-value scanner finds nothing.
 */
import { describe, expect, it } from "vitest";

import {
  allBlocks,
  isAtRule,
  normaliseValue,
  parseCss,
  readSrcFile,
  selectors,
  type CssBlock,
} from "../../test/css";
import { moduleCssViolations } from "../../test/module-css";

const CSS_FILE = "components/ui/StatRow.module.css";

function css(): string {
  return readSrcFile(CSS_FILE);
}

function rules(): CssBlock[] {
  return allBlocks(parseCss(css())).filter((block) => !isAtRule(block));
}

/** Every value `rule` declares for `property`, normalised, in order. */
function values(rule: CssBlock, property: string): string[] {
  return rule.declarations
    .filter((declaration) => declaration.property === property)
    .map((declaration) => normaliseValue(declaration.value));
}

function declares(rule: CssBlock, property: string, value: string): boolean {
  const found = values(rule, property);
  return found.length > 0 && found[found.length - 1] === value;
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

function lastCompound(selector: string): string {
  const parts = compounds(selector);
  return parts[parts.length - 1] ?? "";
}

function hasClass(text: string, name: string): boolean {
  return new RegExp(`\\.${name}(?![\\w-])`).test(text);
}

/** Whether a compound targets `tag`: as its type, or inside `:is()`/`:where()`. */
function targetsTag(compound: string, tag: string): boolean {
  return new RegExp(`(^|[(,\\s])${tag}(?![\\w-])`).test(compound);
}

/** Selectors under the row (`.row` in an earlier compound) whose last compound targets `tag`. */
function rowDescendant(selector: string, tag: string): boolean {
  const parts = compounds(selector);
  return (
    parts.length > 1 &&
    parts.slice(0, -1).some((part) => hasClass(part, "row")) &&
    targetsTag(parts[parts.length - 1], tag)
  );
}

/** The rule's selectors that are the row itself: `.row` or `tr.row`, with `suffix`. */
function isRow(selector: string, suffix = ""): boolean {
  return selector === `.row${suffix}` || selector === `tr.row${suffix}`;
}

const CONTROLS = ["a", "button"] as const;

/** Rules that style the row's control, in any state, `::after` excluded. */
function controlRules(tag: string): CssBlock[] {
  return rules().filter((rule) =>
    selectors(rule).some(
      (selector) =>
        rowDescendant(selector, tag) &&
        !/::?(after|before)/.test(lastCompound(selector)),
    ),
  );
}

function afterRules(tag: string): CssBlock[] {
  return rules().filter((rule) =>
    selectors(rule).some(
      (selector) =>
        rowDescendant(selector, tag) && /::after/.test(lastCompound(selector)),
    ),
  );
}

function stretched(rule: CssBlock): boolean {
  if (declares(rule, "inset", "0")) return true;
  return ["top", "right", "bottom", "left"].every((side) =>
    /^0(px|rem)?$/.test(values(rule, side).at(-1) ?? ""),
  );
}

describe("StatRow.module.css: the shared stat row (F2)", () => {
  it("exists and passes the shared raw-value scanner (tokens only)", () => {
    expect(rules().length).toBeGreaterThan(0);
    expect(moduleCssViolations(css())).toEqual([]);
  });

  it("makes the row position: relative", () => {
    const rowRules = rules().filter((rule) =>
      selectors(rule).some((selector) => isRow(selector)),
    );
    expect(rowRules.length, "a .row rule").toBeGreaterThan(0);
    expect(
      rowRules.some((rule) => declares(rule, "position", "relative")),
    ).toBe(true);
  });

  it.each(["th", "td"])(
    "gives the row's %s cells height: 3rem (48 px)",
    (cell) => {
      const found = rules().filter(
        (rule) =>
          selectors(rule).some(
            (selector) =>
              rowDescendant(selector, cell) &&
              !compounds(selector).some((part) => hasClass(part, "tall")),
          ) && declares(rule, "height", "3rem"),
      );
      expect(found.length).toBeGreaterThan(0);
    },
  );

  it.each(["th", "td"])(
    "gives the tall row's %s cells height: 3.5rem (56 px, a muted second line)",
    (cell) => {
      const found = rules().filter(
        (rule) =>
          selectors(rule).some(
            (selector) =>
              compounds(selector)
                .slice(0, -1)
                .some((part) => hasClass(part, "tall")) &&
              targetsTag(lastCompound(selector), cell),
          ) && declares(rule, "height", "3.5rem"),
      );
      expect(found.length).toBeGreaterThan(0);
    },
  );

  it.each(CONTROLS)(
    "draws the row's control (%s) in --color-text with no underline",
    (tag) => {
      const found = controlRules(tag);
      expect(found.length, `a rule for the row's ${tag}`).toBeGreaterThan(0);
      expect(
        found.some((rule) => declares(rule, "color", "var(--color-text)")),
      ).toBe(true);
      expect(
        found.some(
          (rule) =>
            declares(rule, "text-decoration", "none") ||
            declares(rule, "text-decoration-line", "none"),
        ),
      ).toBe(true);
    },
  );

  it.each(CONTROLS)(
    "never gives the row's control (%s) another colour or an underline, in any state",
    (tag) => {
      for (const rule of controlRules(tag)) {
        for (const value of values(rule, "color"))
          expect(value, rule.prelude).toBe("var(--color-text)");
        for (const property of ["text-decoration", "text-decoration-line"])
          for (const value of values(rule, property))
            expect(value, rule.prelude).toBe("none");
      }
    },
  );

  it.each(CONTROLS)(
    "stretches the row's control (%s) over the row: ::after, absolute, inset 0",
    (tag) => {
      const found = afterRules(tag);
      expect(
        found.length,
        `a ::after rule for the row's ${tag}`,
      ).toBeGreaterThan(0);
      expect(
        found.some(
          (rule) =>
            values(rule, "content").length > 0 &&
            declares(rule, "position", "absolute") &&
            stretched(rule),
        ),
      ).toBe(true);
    },
  );

  it.each([":hover", ":focus-within"])(
    "fills the row with --color-surface-muted on %s",
    (state) => {
      const found = rules().filter((rule) =>
        selectors(rule).some((selector) => isRow(selector, state)),
      );
      expect(found.length, `a .row${state} rule`).toBeGreaterThan(0);
      expect(
        found.some(
          (rule) =>
            declares(rule, "background-color", "var(--color-surface-muted)") ||
            declares(rule, "background", "var(--color-surface-muted)"),
        ),
      ).toBe(true);
    },
  );

  it("keeps the standard focus ring: no outline removed anywhere", () => {
    for (const rule of rules())
      for (const value of values(rule, "outline"))
        expect(value, rule.prelude).not.toMatch(/^(none|0)\b/);
  });

  it("right-aligns figure cells with tabular numbers", () => {
    const figureRules = rules().filter((rule) =>
      selectors(rule).some(
        (selector) =>
          hasClass(lastCompound(selector), "figure") ||
          rowDescendant(selector, "td"),
      ),
    );
    expect(
      figureRules.some((rule) => declares(rule, "text-align", "right")),
    ).toBe(true);
    expect(
      figureRules.some((rule) =>
        declares(rule, "font-variant-numeric", "tabular-nums"),
      ),
    ).toBe(true);
  });
});

/*
 * FRONTEND-073 (UI review F2, Stats › Players results): the list form, in the
 * same file. `StatListRow` (`StatRow.tsx`) is an `li` with `.item`; its one
 * control (the name's link, or the compose picker's button) is stretched
 * over the `li`, and its muted line (`.detail`) sits outside the control.
 *
 * - `.item` is `position: relative` with a `min-height` of `3rem` or
 *   `3.5rem` (48 or 56 px);
 * - its control (`a`, `button`) is `color: var(--color-text)` with no
 *   underline, in every state;
 * - the control's `::after` has `content`, `position: absolute` and `inset: 0`
 *   (or the four offsets 0), for `a` and `button` alike;
 * - `.item:hover` and `.item:focus-within` fill with
 *   `var(--color-surface-muted)`;
 * - `.detail` is `color: var(--color-text-muted)`.
 */

/** Selectors under the item (`.item` in an earlier compound) whose last compound targets `tag`. */
function itemDescendant(selector: string, tag: string): boolean {
  const parts = compounds(selector);
  return (
    parts.length > 1 &&
    parts.slice(0, -1).some((part) => hasClass(part, "item")) &&
    targetsTag(parts[parts.length - 1], tag)
  );
}

function isItem(selector: string, suffix = ""): boolean {
  return selector === `.item${suffix}` || selector === `li.item${suffix}`;
}

describe("StatRow.module.css: the list form (FRONTEND-073)", () => {
  it("makes the item position: relative and at least 48 px tall", () => {
    const own = rules().filter((rule) =>
      selectors(rule).some((selector) => isItem(selector)),
    );
    expect(own.length, "an .item rule").toBeGreaterThan(0);
    expect(own.some((rule) => declares(rule, "position", "relative"))).toBe(
      true,
    );
    expect(
      own.some(
        (rule) =>
          declares(rule, "min-height", "3rem") ||
          declares(rule, "min-height", "3.5rem"),
      ),
    ).toBe(true);
  });

  it.each(CONTROLS)(
    "draws the item's control (%s) in --color-text with no underline, in every state",
    (tag) => {
      const found = rules().filter((rule) =>
        selectors(rule).some(
          (selector) =>
            itemDescendant(selector, tag) &&
            !/::?(after|before)/.test(lastCompound(selector)),
        ),
      );
      expect(found.length, `a rule for the item's ${tag}`).toBeGreaterThan(0);
      expect(
        found.some((rule) => declares(rule, "color", "var(--color-text)")),
      ).toBe(true);
      expect(
        found.some(
          (rule) =>
            declares(rule, "text-decoration", "none") ||
            declares(rule, "text-decoration-line", "none"),
        ),
      ).toBe(true);
      for (const rule of found) {
        for (const value of values(rule, "color"))
          expect(value, rule.prelude).toBe("var(--color-text)");
        for (const property of ["text-decoration", "text-decoration-line"])
          for (const value of values(rule, property))
            expect(value, rule.prelude).toBe("none");
      }
    },
  );

  it.each(CONTROLS)(
    "stretches the item's control (%s) over the item: ::after, absolute, inset 0",
    (tag) => {
      const found = rules().filter((rule) =>
        selectors(rule).some(
          (selector) =>
            itemDescendant(selector, tag) &&
            /::after/.test(lastCompound(selector)),
        ),
      );
      expect(
        found.some(
          (rule) =>
            values(rule, "content").length > 0 &&
            declares(rule, "position", "absolute") &&
            stretched(rule),
        ),
      ).toBe(true);
    },
  );

  it.each([":hover", ":focus-within"])(
    "fills the item with --color-surface-muted on %s",
    (state) => {
      const found = rules().filter((rule) =>
        selectors(rule).some((selector) => isItem(selector, state)),
      );
      expect(found.length, `an .item${state} rule`).toBeGreaterThan(0);
      expect(
        found.some(
          (rule) =>
            declares(rule, "background-color", "var(--color-surface-muted)") ||
            declares(rule, "background", "var(--color-surface-muted)"),
        ),
      ).toBe(true);
    },
  );

  it("mutes the item's second line", () => {
    const found = rules().filter((rule) =>
      selectors(rule).some((selector) =>
        hasClass(lastCompound(selector), "detail"),
      ),
    );
    expect(found.length, "a .detail rule").toBeGreaterThan(0);
    expect(
      found.some((rule) => declares(rule, "color", "var(--color-text-muted)")),
    ).toBe(true);
  });
});

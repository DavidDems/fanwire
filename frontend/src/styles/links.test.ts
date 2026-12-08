/**
 * FRONTEND-069 (UI review F1): no underline on any standalone link.
 *
 * Static over the stylesheets (`verification.md` §2a): jsdom applies no CSS,
 * so these read the files with `test/css.ts`'s parser.
 *
 * - **The base link rule is in `:where()`.** `base.css` loads after module
 *   CSS in the build (`0x08a-frontend-shell.md`), so a bare `a` rule of equal
 *   weight would beat a module's `.row a`. `:where(a)` has no specificity:
 *   every module class wins whatever the bundle order. It sets
 *   `color: var(--color-link)` and `text-decoration: none`, and no rule that
 *   reaches a bare `a` (at rest, `:hover` or `:focus-visible`) underlines it
 *   (ADR 0052 note A: no underline on any standalone link, at rest, on hover
 *   or on focus). The global `:focus-visible` ring stays (A3,
 *   `base.test.ts`): no link rule takes the outline away.
 * - **Prose keeps its underline** through its own module class, at rest (and
 *   so on hover and focus, which no rule there takes away): a post's game
 *   mentions (`PostNode.module.css` `.text a`), the notification sentences
 *   (`Notifications.module.css`; which links carry the class is
 *   `components/ui/prose-links.test.tsx`'s), "Pick a game" in the rail card
 *   (`PicksThisWeek.module.css` `.count a`) and "Schedule" in Your picks'
 *   empty state (`YourPicks.module.css`).
 * - **The level controls that read as links** (`StatsNav.module.css`
 *   `.control`, `StatsPicker.module.css` `.level`) set
 *   `text-decoration: none`, and nothing underlines them in any state.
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
} from "../test/css";

const BASE = "styles/base.css";

/** Style rules at any depth (inside `@media`, `@layer` or nested). */
function styleRules(css: string): CssBlock[] {
  return allBlocks(parseCss(css)).filter((block) => !isAtRule(block));
}

function rulesOf(file: string): CssBlock[] {
  return styleRules(readSrcFile(file));
}

/** The last declaration of `property` in `rule` (as the cascade reads it), normalised. */
function declared(rule: CssBlock, property: string): string | undefined {
  const found = [...rule.declarations]
    .reverse()
    .find((declaration) => declaration.property === property);
  return found === undefined ? undefined : normaliseValue(found.value);
}

/** The rule draws an underline: `text-decoration` or `text-decoration-line` says so. */
function underlines(rule: CssBlock): boolean {
  return ["text-decoration", "text-decoration-line"].some((property) =>
    /\bunderline\b/.test(declared(rule, property) ?? ""),
  );
}

/** The rule takes the line away: `text-decoration(-line)` is `none`. */
function removesDecoration(rule: CssBlock): boolean {
  return ["text-decoration", "text-decoration-line"].some(
    (property) => declared(rule, property) === "none",
  );
}

/** Splits `text` on `separator` characters outside parentheses and brackets. */
function splitTopLevel(text: string, separator: RegExp): string[] {
  const parts: string[] = [];
  let depth = 0;
  let current = "";
  for (const character of text) {
    if (character === "(" || character === "[") depth += 1;
    if (character === ")" || character === "]") depth -= 1;
    if (depth === 0 && separator.test(character)) {
      if (current.trim() !== "") parts.push(current.trim());
      current = "";
      continue;
    }
    current += character;
  }
  if (current.trim() !== "") parts.push(current.trim());
  return parts;
}

/** States a link can be in: none of them make a selector less general. */
const STATE_SOURCE =
  ":(hover|focus-visible|focus-within|focus|active|visited|link|any-link)(?![\\w-])";

function stripStates(selector: string): string {
  return selector.replace(new RegExp(STATE_SOURCE, "g"), "");
}

function hasState(selector: string): boolean {
  return new RegExp(STATE_SOURCE).test(selector);
}

/**
 * Whether one compound selector reaches every link: `a`, `*` or nothing
 * (`:hover`), with any link state or attribute (`a[href]`), or a `:where()` /
 * `:is()` whose list holds such a compound. A class, an id or another
 * element narrows it to something that is not a bare link.
 */
function compoundReachesLink(compound: string): boolean {
  const rest = stripStates(compound).replace(/\[[^\]]*\]/g, "");
  const match = /:(?:where|is)\(/.exec(rest);
  if (match !== null) {
    const start = match.index + match[0].length;
    let depth = 1;
    let cursor = start;
    while (cursor < rest.length && depth > 0) {
      if (rest[cursor] === "(") depth += 1;
      if (rest[cursor] === ")") depth -= 1;
      cursor += 1;
    }
    const inner = rest.slice(start, cursor - 1);
    if (!splitTopLevel(inner, /,/).some(selectorReachesLink)) return false;
    const outside = (rest.slice(0, match.index) + rest.slice(cursor)).trim();
    return compoundReachesLink(outside === "" ? "*" : outside);
  }
  return rest === "" || rest === "*" || rest === "a";
}

/** Ancestors that hold every link on the page: no narrowing at all. */
const DOCUMENT_ANCESTOR = /^(\*|html|body|:root)$/;

/**
 * Whether a selector reaches a link with no class of its own around it: its
 * last compound reaches a link and every compound before it is the document.
 */
function selectorReachesLink(selector: string): boolean {
  const compounds = splitTopLevel(selector, /[\s>+~]/);
  if (compounds.length === 0) return false;
  const last = compounds[compounds.length - 1];
  return (
    compoundReachesLink(last) &&
    compounds.slice(0, -1).every((compound) => DOCUMENT_ANCESTOR.test(compound))
  );
}

/** A selector holds a bare `a` type selector outside any `:where()`. */
function bareTypeOutsideWhere(selector: string): boolean {
  let rest = selector;
  for (;;) {
    const index = rest.indexOf(":where(");
    if (index === -1) break;
    let depth = 1;
    let cursor = index + ":where(".length;
    while (cursor < rest.length && depth > 0) {
      if (rest[cursor] === "(") depth += 1;
      if (rest[cursor] === ")") depth -= 1;
      cursor += 1;
    }
    rest = rest.slice(0, index) + " " + rest.slice(cursor);
  }
  return /(^|[\s>+~(,])a(?=$|[\s:.[#>+~),])/.test(rest);
}

/** Rules among `rules` with at least one selector that reaches a bare link. */
function linkRules(rules: CssBlock[]): CssBlock[] {
  return rules.filter((rule) => selectors(rule).some(selectorReachesLink));
}

describe("the bare-link reader (pinned on fixtures, so it cannot pass vacuously)", () => {
  it.each([
    "a",
    "a:hover",
    "a:focus-visible",
    "a[href]",
    ":where(a)",
    ":where(a):hover",
    ":where(a):focus-visible",
    ":where(a:hover)",
    ":where(a, button)",
    ":is(a):hover",
    "body a",
    ":focus-visible",
    "*:hover",
  ])("reads %s as reaching every link", (selector) => {
    expect(selectorReachesLink(selector)).toBe(true);
  });

  it.each([
    ".text a",
    ".control",
    "a.link",
    ":where(button)",
    ":where(button):hover",
    "button:focus-visible",
    "p a",
    "nav a:hover",
  ])("reads %s as not a bare link", (selector) => {
    expect(selectorReachesLink(selector)).toBe(false);
  });

  it("finds an underline on hover or focus, by shorthand or longhand", () => {
    const rules = styleRules(`
      :where(a) { text-decoration: none; }
      a:hover { text-decoration: underline; }
      :where(a):focus-visible { text-decoration-line: underline; }
      .text a { text-decoration-line: underline; }
    `);
    expect(
      linkRules(rules)
        .filter(underlines)
        .map((rule) => rule.prelude),
    ).toEqual(["a:hover", ":where(a):focus-visible"]);
  });

  it("tells a bare a type selector from one inside :where()", () => {
    expect(bareTypeOutsideWhere("a")).toBe(true);
    expect(bareTypeOutsideWhere("a:hover")).toBe(true);
    expect(bareTypeOutsideWhere(":is(a):hover")).toBe(true);
    expect(bareTypeOutsideWhere(":where(a)")).toBe(false);
    expect(bareTypeOutsideWhere(":where(a):hover")).toBe(false);
    expect(bareTypeOutsideWhere(":where(a):focus-visible")).toBe(false);
  });
});

describe("base.css: the link rule (no underline on any standalone link)", () => {
  const WHERE_A = /^:where\(([^()]*)\)$/;

  /** Rules whose selector is `:where(…)` alone, with `a` in its list. */
  function whereARules(): CssBlock[] {
    return rulesOf(BASE).filter((rule) =>
      selectors(rule).some((selector) => {
        const match = WHERE_A.exec(selector);
        return (
          match !== null &&
          splitTopLevel(match[1], /,/).some((item) => item === "a")
        );
      }),
    );
  }

  it("has a :where(a) rule", () => {
    expect(
      whereARules().length,
      "a :where(a) rule in base.css",
    ).toBeGreaterThan(0);
  });

  it(":where(a) draws links in var(--color-link)", () => {
    expect(whereARules().map((rule) => declared(rule, "color"))).toContain(
      "var(--color-link)",
    );
  });

  it(":where(a) sets text-decoration: none, so a link has no underline at rest", () => {
    expect(
      whereARules().some(
        (rule) =>
          declared(rule, "text-decoration") === "none" ||
          declared(rule, "text-decoration-line") === "none",
      ),
      ":where(a) { text-decoration: none }",
    ).toBe(true);
  });

  it("styles links only inside :where(), so every module class wins", () => {
    const bare = rulesOf(BASE)
      .flatMap((rule) => selectors(rule))
      .filter(bareTypeOutsideWhere);
    expect(bare, "link selectors outside :where()").toEqual([]);
  });

  it("underlines a bare link in no rule: not at rest, not on :hover, not on :focus-visible", () => {
    const offenders = linkRules(rulesOf(BASE))
      .filter(underlines)
      .map((rule) => rule.prelude);
    expect(offenders).toEqual([]);
  });

  it("keeps the global focus ring: no link rule takes the outline away", () => {
    const offenders = linkRules(rulesOf(BASE))
      .filter((rule) =>
        ["outline", "outline-style", "outline-width"].some((property) =>
          /^(none|0|0px)$/.test(declared(rule, property) ?? ""),
        ),
      )
      .map((rule) => rule.prelude);
    expect(offenders).toEqual([]);
  });
});

describe("links inside sentences keep their underline, from their own module class", () => {
  /** A rule at rest: no state pseudo-class in any of its selectors. */
  function atRest(rule: CssBlock): boolean {
    return selectors(rule).every((selector) => !hasState(selector));
  }

  /** Rules that underline, with at least one selector at rest. */
  function restingUnderlines(file: string): CssBlock[] {
    return rulesOf(file).filter(
      (rule) =>
        underlines(rule) &&
        selectors(rule).some((selector) => !hasState(selector)),
    );
  }

  function preludes(rules: CssBlock[]): string[] {
    return rules.flatMap((rule) => selectors(rule)).filter((s) => !hasState(s));
  }

  it("PostNode.module.css underlines .text a (a post's game mentions)", () => {
    expect(
      preludes(restingUnderlines("features/feed/PostNode.module.css")),
    ).toContain(".text a");
  });

  it("PicksThisWeek.module.css underlines .count a (Pick a game, after No open picks this week.)", () => {
    expect(
      preludes(
        restingUnderlines("features/predictions/PicksThisWeek.module.css"),
      ),
    ).toContain(".count a");
  });

  it("Notifications.module.css underlines the links of its sentences", () => {
    expect(
      restingUnderlines("features/notifications/Notifications.module.css")
        .length,
      "a rule at rest with text-decoration-line: underline",
    ).toBeGreaterThan(0);
  });

  it("YourPicks.module.css underlines Schedule in its empty state's sentence", () => {
    expect(
      restingUnderlines("features/predictions/YourPicks.module.css").length,
      "a rule at rest with text-decoration-line: underline",
    ).toBeGreaterThan(0);
  });

  it.each([
    "features/feed/PostNode.module.css",
    "features/notifications/Notifications.module.css",
    "features/predictions/PicksThisWeek.module.css",
    "features/predictions/YourPicks.module.css",
  ])("%s takes the underline away on no hover or focus", (file) => {
    const offenders = rulesOf(file)
      .filter((rule) => !atRest(rule) && removesDecoration(rule))
      .map((rule) => rule.prelude);
    expect(offenders).toEqual([]);
  });
});

describe("level controls that read as links lose the underline", () => {
  it.each([
    ["components/stats-nav/StatsNav.module.css", "control"],
    ["features/compose/StatsPicker.module.css", "level"],
  ])(
    "%s: .%s sets text-decoration: none and nothing underlines it",
    (file, name) => {
      const rules = rulesOf(file);
      const own = new RegExp(`\\.${name}(?![\\w-])`);
      const exact = rules.filter((rule) =>
        selectors(rule).includes(`.${name}`),
      );
      expect(exact.length, `a .${name} rule`).toBeGreaterThan(0);
      expect(
        exact.some(removesDecoration),
        `.${name} { text-decoration: none }`,
      ).toBe(true);

      const underlining = rules
        .filter(
          (rule) =>
            selectors(rule).some((selector) => {
              const compounds = splitTopLevel(selector, /[\s>+~]/);
              return own.test(compounds[compounds.length - 1] ?? "");
            }) && underlines(rule),
        )
        .map((rule) => rule.prelude);
      expect(underlining).toEqual([]);
    },
  );
});

/**
 * FRONTEND-078 (UI review F25): a post card shows that its surface is
 * clickable. Static over `PostNode.module.css` and `PostAction.module.css`
 * (`verification.md` §2a): jsdom applies no CSS, so the rules are read from
 * the files with `test/css.ts`'s parser.
 *
 * - `.post` (the card, `PostNode.tsx`'s `Card`) and `.quoted` (the quoted
 *   original's box, `QuotedOriginal`, which opens its own thread) show a
 *   pointer, and on `:hover` fill with `--color-surface-muted`.
 * - No link-coloured text sits on that fill (`accessibility.md`: the dark
 *   `--color-link` is never on `--color-surface-muted`, never under a hover
 *   fill). Inside a hovered card, every link the card's module leaves in
 *   `--color-link` takes `--color-text`: the post text's game mentions
 *   (`.text a`, and the quoted original's `.quotedText a`), Show this thread
 *   (`.showThread`), and the author and reposter names (`.author`,
 *   `.reposter`), which `base.css`'s `:where(a)` colours as links.
 * - ADR 0052 note A: `.timeLink:hover`, `.showThread:hover` and
 *   `PostAction.module.css`'s `.countLink:hover` draw no underline.
 *
 * Rules are matched by selector, whatever their order or grouping: a hover
 * rule may name its target directly, inside `:is()`/`:where()`, or reach it
 * as any `a`. Nested rules (`&:hover`) are resolved against their parent.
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

const POST_NODE = "features/feed/PostNode.module.css";
const POST_ACTION = "features/feed/PostAction.module.css";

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
    if (isAtRule(block)) {
      // Forced colours repaint everything in system colours: not this rule.
      if (/forced-colors/.test(block.prelude)) return [];
      return flatRules(block.children, parents);
    }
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

function rulesOf(file: string): Rule[] {
  return flatRules(parseCss(readSrcFile(file))).flatMap((rule) =>
    expand(rule.selector).map((selector) => ({ ...rule, selector })),
  );
}

/** The last declared value of `property` in `block`, normalised. */
function declared(block: CssBlock, property: string): string | undefined {
  const found = [...block.declarations]
    .reverse()
    .find((declaration) => declaration.property === property);
  return found === undefined ? undefined : normaliseValue(found.value);
}

function declares(rule: Rule, properties: string[], value: RegExp): boolean {
  return properties.some((property) =>
    value.test(declared(rule.block, property) ?? ""),
  );
}

/** A selector's compounds, split on descendant and child combinators. */
function compounds(selector: string): string[] {
  const parts: string[] = [];
  let depth = 0;
  let current = "";
  for (const character of selector) {
    if (character === "(" || character === "[") depth += 1;
    if (character === ")" || character === "]") depth -= 1;
    if (depth === 0 && /[\s>+~]/.test(character)) {
      if (current !== "") parts.push(current);
      current = "";
    } else current += character;
  }
  if (current !== "") parts.push(current);
  return parts;
}

function hasClass(compound: string, name: string): boolean {
  return new RegExp(`\\.${name}(?![\\w-])`).test(compound);
}

/** The compound is the surface `name` itself, hovered. */
function isHovered(compound: string, name: string): boolean {
  return hasClass(compound, name) && /:hover(?![\w-])/.test(compound);
}

/** A one-compound selector for the surface `name` (any pseudo-class). */
function isSurface(selector: string, name: string): boolean {
  const parts = compounds(selector);
  return parts.length === 1 && hasClass(parts[0], name);
}

/**
 * The rest of a selector after its hovered `surface` reaches `target`
 * (`.text a`, `.author`): it ends with the target's compounds, or its last
 * compound is a bare `a` (any state) that does not exclude the target.
 */
function reachesUnderHover(
  selector: string,
  surfaces: string[],
  target: string,
): boolean {
  const parts = compounds(selector);
  const at = parts.findIndex((part) =>
    surfaces.some((surface) => isHovered(part, surface)),
  );
  if (at === -1) return false;
  const rest = parts.slice(at + 1);
  if (rest.length === 0) return false;
  const wanted = compounds(target);
  const tail = rest.slice(-wanted.length);
  const strip = (part: string) => part.replace(/:(?!not\()[\w-]+/g, "");
  if (
    tail.length === wanted.length &&
    tail.every((part, index) => strip(part) === wanted[index])
  ) {
    return true;
  }
  const last = rest[rest.length - 1];
  if (!/^a(?![\w-])/.test(last)) return false;
  const targetClasses = target.match(/\.[\w-]+/g) ?? [];
  const excluded = [...last.matchAll(/:not\(([^)]*)\)/g)].map(
    (match) => match[1],
  );
  return !excluded.some((list) =>
    targetClasses.some((name) => list.includes(name)),
  );
}

const postNode = rulesOf(POST_NODE);
const postAction = rulesOf(POST_ACTION);

describe.each(["post", "quoted"])(
  "PostNode.module.css: the .%s surface invites a click (F25)",
  (surface) => {
    it("shows a pointer", () => {
      const own = postNode.filter((rule) => isSurface(rule.selector, surface));

      expect(
        own.some((rule) => declares(rule, ["cursor"], /^pointer$/)),
        `.${surface} has cursor: pointer`,
      ).toBe(true);
    });

    it("fills with --color-surface-muted on hover", () => {
      const hovered = postNode.filter((rule) => {
        const parts = compounds(rule.selector);
        return parts.length === 1 && isHovered(parts[0], surface);
      });

      expect(
        hovered.some((rule) =>
          declares(
            rule,
            ["background-color", "background"],
            /^var\(--color-surface-muted\)$/,
          ),
        ),
        `.${surface}:hover fills with --color-surface-muted`,
      ).toBe(true);
    });
  },
);

describe("PostNode.module.css: no link colour on the hover fill (F25)", () => {
  /** The link-coloured text a card holds, as the card's module names it. */
  const TARGETS: Array<[string, string[]]> = [
    [".text a", ["post"]],
    [".quotedText a", ["post", "quoted"]],
    [".showThread", ["post"]],
    [".author", ["post", "quoted"]],
    [".reposter", ["post"]],
  ];

  it.each(TARGETS)(
    "%s takes --color-text inside a hovered card",
    (target, surfaces) => {
      const recoloured = postNode.filter(
        (rule) =>
          reachesUnderHover(rule.selector, surfaces, target) &&
          declares(rule, ["color"], /^var\(--color-text\)$/),
      );

      expect(
        recoloured.map((rule) => rule.selector),
        `a rule under ${surfaces.map((name) => `.${name}:hover`).join(" or ")} colours ${target} var(--color-text)`,
      ).not.toEqual([]);
    },
  );

  it("keeps the game mentions' underline on hover", () => {
    const takesItAway = postNode.filter(
      (rule) =>
        (reachesUnderHover(rule.selector, ["post", "quoted"], ".text a") ||
          reachesUnderHover(
            rule.selector,
            ["post", "quoted"],
            ".quotedText a",
          )) &&
        declares(rule, ["text-decoration", "text-decoration-line"], /^none$/),
    );

    expect(takesItAway.map((rule) => rule.selector)).toEqual([]);
  });
});

describe("ADR 0052 note A: no underline on a standalone link's hover", () => {
  const RULES: Record<string, Rule[]> = {
    [POST_NODE]: postNode,
    [POST_ACTION]: postAction,
  };
  const CASES: Array<[string, string]> = [
    [POST_NODE, "timeLink"],
    [POST_NODE, "showThread"],
    [POST_ACTION, "countLink"],
  ];

  it.each(CASES)("%s .%s:hover draws no underline", (file, name) => {
    const underlining = RULES[file]
      .filter((rule) => {
        const last = compounds(rule.selector).at(-1) ?? "";
        return hasClass(last, name) && /:hover(?![\w-])/.test(last);
      })
      .filter((rule) =>
        declares(
          rule,
          ["text-decoration", "text-decoration-line"],
          /\bunderline\b/,
        ),
      )
      .map((rule) => rule.selector);

    expect(underlining).toEqual([]);
  });
});

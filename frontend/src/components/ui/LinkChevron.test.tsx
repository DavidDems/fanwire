/**
 * FRONTEND-069: `LinkChevron`, the shared icon that ends a standalone text
 * link (UI review F1: "some links get an icon to make the link evident").
 *
 * The interface this file pins:
 *
 * - `components/ui/LinkChevron.tsx` has the **named** export `LinkChevron`,
 *   no props needed.
 * - It renders the existing lucide `ChevronDownIcon` (its one path, unchanged)
 *   at 16 px, `aria-hidden="true"` (it names nothing: the link keeps its
 *   text, `accessibility.md` A14), drawn in `currentColor`.
 * - `LinkChevron.module.css` turns it a quarter counter-clockwise
 *   (`transform: rotate(-90deg)`, the other way from `Dialog`'s Back icon) so
 *   it points forward, with `flex: none` so a wrapping link never squeezes it;
 *   the svg carries that rule's class.
 * - No icon is added to `components/ui/icons/index.tsx`
 *   (`icons.test.tsx`: "twenty Lucide icons in all", unchanged).
 *
 * jsdom applies no CSS, so the rule is read from the file (`test/css.ts`) and
 * the class through the module's own export (`verification.md` §2c).
 */
import { render } from "@testing-library/react";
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
import { ChevronDownIcon } from "./icons";
import { LinkChevron } from "./LinkChevron";
import styles from "./LinkChevron.module.css";

const CSS_FILE = "components/ui/LinkChevron.module.css";

function svgOf(container: HTMLElement): SVGSVGElement {
  const svgs = container.querySelectorAll("svg");
  expect(svgs, "exactly one svg").toHaveLength(1);
  return svgs[0];
}

function declared(rule: CssBlock, property: string): string | undefined {
  const found = [...rule.declarations]
    .reverse()
    .find((declaration) => declaration.property === property);
  return found === undefined ? undefined : normaliseValue(found.value);
}

/** The class names a rule's selector targets directly: `.name` with nothing after it. */
function classesOf(rule: CssBlock): string[] {
  return selectors(rule)
    .map((selector) => /^\.([\w-]+)$/.exec(selector)?.[1])
    .filter((name): name is string => name !== undefined);
}

function rules(): CssBlock[] {
  return allBlocks(parseCss(readSrcFile(CSS_FILE))).filter(
    (block) => !isAtRule(block),
  );
}

/** Whether the svg carries a class whose rule sets `property` to `value`. */
function svgHasRule(
  svg: SVGSVGElement,
  property: string,
  value: string,
): boolean {
  return rules()
    .filter((rule) => declared(rule, property) === value)
    .flatMap(classesOf)
    .some((name) => svg.classList.contains(styles[name]));
}

describe("LinkChevron", () => {
  it("renders one svg, hidden from assistive technology", () => {
    const { container } = render(<LinkChevron />);

    const svg = svgOf(container);
    expect(svg).toHaveAttribute("aria-hidden", "true");
    expect(svg).toHaveAttribute("focusable", "false");
    expect(container.textContent).toBe("");
  });

  it("is lucide's chevron-down, unchanged, at 16 px in currentColor", () => {
    const { container } = render(<LinkChevron />);
    const reference = render(<ChevronDownIcon />).container;

    const svg = svgOf(container);
    expect(svg).toHaveAttribute("width", "16");
    expect(svg).toHaveAttribute("height", "16");
    expect(svg).toHaveAttribute("stroke", "currentColor");
    const paths = (root: Element) =>
      [...root.querySelectorAll("path")].map((path) => path.getAttribute("d"));
    expect(paths(svg)).toEqual(paths(svgOf(reference)));
  });

  it("turns a quarter counter-clockwise: the svg's class sets transform: rotate(-90deg)", () => {
    const { container } = render(<LinkChevron />);

    expect(svgHasRule(svgOf(container), "transform", "rotate(-90deg)")).toBe(
      true,
    );
  });

  it("never shrinks: the svg's class sets flex: none", () => {
    const { container } = render(<LinkChevron />);

    expect(svgHasRule(svgOf(container), "flex", "none")).toBe(true);
  });
});
